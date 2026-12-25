#include "offline/process.hh"

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <thread>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
extern char** environ;
#endif

namespace zenbridge::offline {

#if defined(_WIN32)

namespace {
std::wstring quote(const std::wstring& s) {
	return L"\"" + s + L"\"";
}
} // namespace

ProcessResult run_process(const std::filesystem::path& exe,
                          const std::vector<std::string>& args,
                          const std::filesystem::path& stdout_file,
                          unsigned timeout_ms,
                          std::uint64_t memory_limit_bytes) {
	ProcessResult result;

	SECURITY_ATTRIBUTES sa {sizeof(sa), nullptr, TRUE}; // uchwyt dziedziczony
	HANDLE out = CreateFileW(stdout_file.c_str(), GENERIC_WRITE, FILE_SHARE_READ, &sa, CREATE_ALWAYS,
	                         FILE_ATTRIBUTE_NORMAL, nullptr);
	if (out == INVALID_HANDLE_VALUE) {
		result.error = "nie można utworzyć pliku wyjściowego";
		return result;
	}
	HANDLE nul = CreateFileW(L"NUL", GENERIC_WRITE, FILE_SHARE_WRITE, &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);

	std::wstring cmd = quote(exe.wstring());
	for (auto const& a : args) {
		cmd += L" " + quote(std::filesystem::path(a).wstring());
	}

	STARTUPINFOW si {};
	si.cb = sizeof(si);
	si.dwFlags = STARTF_USESTDHANDLES;
	si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
	si.hStdOutput = out;
	si.hStdError = nul;
	PROCESS_INFORMATION pi {};
	// Wyłączamy okno błędu systemu przy awarii potomka, aby nie blokował oczekiwania.
	DWORD flags = CREATE_NO_WINDOW | (memory_limit_bytes ? CREATE_SUSPENDED : 0);
	BOOL ok = CreateProcessW(nullptr, cmd.data(), nullptr, nullptr, TRUE, flags, nullptr, nullptr, &si, &pi);
	CloseHandle(out);
	if (nul != INVALID_HANDLE_VALUE) CloseHandle(nul);
	if (!ok) {
		result.error = "CreateProcess nie powiodło się, kod " + std::to_string(GetLastError());
		return result;
	}
	result.started = true;
	HANDLE job = nullptr;
	if (memory_limit_bytes) {
		// Obiekt zadania z limitem pamięci procesu; KILL_ON_JOB_CLOSE sprząta potomka, gdyby ZenBridge zakończył się wcześniej.
		job = CreateJobObjectW(nullptr, nullptr);
		if (job) {
			JOBOBJECT_EXTENDED_LIMIT_INFORMATION info {};
			info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
			info.ProcessMemoryLimit = static_cast<SIZE_T>(memory_limit_bytes);
			if (SetInformationJobObject(job, JobObjectExtendedLimitInformation, &info, sizeof(info)) &&
			    AssignProcessToJobObject(job, pi.hProcess)) {
				result.memory_limit_applied = true;
			}
		}
		ResumeThread(pi.hThread);
	}

	DWORD wait = WaitForSingleObject(pi.hProcess, timeout_ms);
	if (wait == WAIT_TIMEOUT) {
		TerminateProcess(pi.hProcess, 1);
		WaitForSingleObject(pi.hProcess, 5000);
		result.timed_out = true;
	} else {
		DWORD code = 0;
		GetExitCodeProcess(pi.hProcess, &code);
		result.exit_code = static_cast<int>(code);
		// Kody 0xC0000000 i wyższe oznaczają wyjątek systemowy (np. naruszenie ochrony pamięci).
		if ((code & 0xC0000000u) == 0xC0000000u) result.crashed = true;
	}
	CloseHandle(pi.hThread);
	CloseHandle(pi.hProcess);
	if (job) CloseHandle(job);
	return result;
}

struct WorkerProcess::Impl {
	HANDLE process = nullptr, thread = nullptr, in_write = nullptr, out_read = nullptr, job = nullptr;
};

WorkerProcess::~WorkerProcess() { kill_and_reset(); }

bool WorkerProcess::start(const std::filesystem::path& exe, const std::vector<std::string>& args, std::uint64_t memory_limit_bytes) {
	kill_and_reset();
	SECURITY_ATTRIBUTES sa {sizeof(sa), nullptr, TRUE};
	HANDLE in_read = nullptr, in_write = nullptr, out_read = nullptr, out_write = nullptr;
	if (!CreatePipe(&in_read, &in_write, &sa, 0) || !CreatePipe(&out_read, &out_write, &sa, 0)) return false;
	SetHandleInformation(in_write, HANDLE_FLAG_INHERIT, 0);
	SetHandleInformation(out_read, HANDLE_FLAG_INHERIT, 0);
	HANDLE nul = CreateFileW(L"NUL", GENERIC_WRITE, FILE_SHARE_WRITE, &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
	std::wstring cmd = quote(exe.wstring());
	for (auto const& a : args) cmd += L" " + quote(std::filesystem::path(a).wstring());
	STARTUPINFOW si {};
	si.cb = sizeof(si);
	si.dwFlags = STARTF_USESTDHANDLES;
	si.hStdInput = in_read;
	si.hStdOutput = out_write;
	si.hStdError = nul;
	PROCESS_INFORMATION pi {};
	BOOL ok = CreateProcessW(nullptr, cmd.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED, nullptr, nullptr, &si, &pi);
	CloseHandle(in_read);
	CloseHandle(out_write);
	if (nul != INVALID_HANDLE_VALUE) CloseHandle(nul);
	if (!ok) {
		CloseHandle(in_write);
		CloseHandle(out_read);
		return false;
	}
	impl_ = new Impl;
	impl_->process = pi.hProcess;
	impl_->thread = pi.hThread;
	impl_->in_write = in_write;
	impl_->out_read = out_read;
	// Obiekt zadania: potomek ginie razem z nadzorcą; opcjonalnie limit pamięci.
	impl_->job = CreateJobObjectW(nullptr, nullptr);
	if (impl_->job) {
		JOBOBJECT_EXTENDED_LIMIT_INFORMATION info {};
		info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | (memory_limit_bytes ? JOB_OBJECT_LIMIT_PROCESS_MEMORY : 0);
		info.ProcessMemoryLimit = static_cast<SIZE_T>(memory_limit_bytes);
		if (SetInformationJobObject(impl_->job, JobObjectExtendedLimitInformation, &info, sizeof(info))) AssignProcessToJobObject(impl_->job, pi.hProcess);
	}
	ResumeThread(pi.hThread);
	buffer_.clear();
	exit_description_.clear();
	return true;
}

bool WorkerProcess::write_line(const std::string& line) {
	if (!impl_) return false;
	std::string data = line + "\n";
	size_t off = 0;
	while (off < data.size()) {
		DWORD written = 0;
		if (!WriteFile(impl_->in_write, data.data() + off, static_cast<DWORD>(data.size() - off), &written, nullptr) || written == 0) return false;
		off += written;
	}
	return true;
}

WorkerProcess::ReadStatus WorkerProcess::read_line(std::string& out, unsigned timeout_ms) {
	if (!impl_) return ReadStatus::Closed;
	auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
	[[maybe_unused]] const auto wait_start = std::chrono::steady_clock::now();
	for (;;) {
		if (auto nl = buffer_.find('\n'); nl != std::string::npos) {
			out = buffer_.substr(0, nl);
			buffer_.erase(0, nl + 1);
			if (!out.empty() && out.back() == '\r') out.pop_back();
			return ReadStatus::Line;
		}
		DWORD avail = 0;
		if (!PeekNamedPipe(impl_->out_read, nullptr, 0, nullptr, &avail, nullptr)) {
			DWORD code = 0;
			GetExitCodeProcess(impl_->process, &code);
			exit_description_ = "exit code " + std::to_string(code);
			return ReadStatus::Closed;
		}
		if (avail > 0) {
			char chunk[65536];
			DWORD got = 0;
			if (!ReadFile(impl_->out_read, chunk, static_cast<DWORD>(std::min<size_t>(sizeof chunk, avail)), &got, nullptr) || got == 0) return ReadStatus::Closed;
			buffer_.append(chunk, got);
			continue;
		}
		if (WaitForSingleObject(impl_->process, 0) == WAIT_OBJECT_0) {
			DWORD code = 0;
			GetExitCodeProcess(impl_->process, &code);
			exit_description_ = ((code & 0xC0000000u) == 0xC0000000u ? "crashed, exception code " : "exit code ") + std::to_string(code);
			return ReadStatus::Closed;
		}
		const auto now = std::chrono::steady_clock::now();
		if (now >= deadline) return ReadStatus::Timeout;
		// W Windows Sleep(2) trwa do taktu zegara (ok. 15,6 ms) i dominował czas każdego krótkiego polecenia.
		// Przez pierwsze 20 ms oddajemy tylko procesor; dłuższe polecenia czekają ze snem, bez zajmowania rdzenia.
		if (now - wait_start < std::chrono::milliseconds(20)) std::this_thread::yield();
		else std::this_thread::sleep_for(std::chrono::milliseconds(2));
	}
}

bool WorkerProcess::alive() { return impl_ && WaitForSingleObject(impl_->process, 0) == WAIT_TIMEOUT; }

void WorkerProcess::kill_and_reset() {
	if (!impl_) return;
	if (WaitForSingleObject(impl_->process, 0) == WAIT_TIMEOUT) {
		TerminateProcess(impl_->process, 1);
		WaitForSingleObject(impl_->process, 5000);
	}
	CloseHandle(impl_->in_write);
	CloseHandle(impl_->out_read);
	CloseHandle(impl_->thread);
	CloseHandle(impl_->process);
	if (impl_->job) CloseHandle(impl_->job);
	delete impl_;
	impl_ = nullptr;
	buffer_.clear();
}

std::filesystem::path current_executable_path() {
	wchar_t buffer[32768];
	DWORD n = GetModuleFileNameW(nullptr, buffer, 32768);
	return n == 0 ? std::filesystem::path() : std::filesystem::path(std::wstring(buffer, n));
}

#else

ProcessResult run_process(const std::filesystem::path& exe,
                          const std::vector<std::string>& args,
                          const std::filesystem::path& stdout_file,
                          unsigned timeout_ms,
                          std::uint64_t memory_limit_bytes) {
	ProcessResult result;

	posix_spawn_file_actions_t actions;
	posix_spawn_file_actions_init(&actions);
	posix_spawn_file_actions_addopen(&actions, STDOUT_FILENO, stdout_file.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
	posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0);

	std::string exe_s = exe.string();
	std::vector<std::string> storage;
	storage.push_back(exe_s);
	for (auto const& a : args) storage.push_back(a);
	std::vector<char*> argv;
	for (auto& s : storage) argv.push_back(s.data());
	argv.push_back(nullptr);

	pid_t pid = 0;
	int rc = posix_spawn(&pid, exe_s.c_str(), &actions, nullptr, argv.data(), environ);
	posix_spawn_file_actions_destroy(&actions);
	if (rc != 0) {
		result.error = std::string("posix_spawn nie powiodło się, errno ") + std::to_string(rc);
		return result;
	}
	result.started = true;
#if defined(__linux__)
	if (memory_limit_bytes) {
		struct rlimit lim {};
		lim.rlim_cur = lim.rlim_max = static_cast<rlim_t>(memory_limit_bytes);
		result.memory_limit_applied = prlimit(pid, RLIMIT_AS, &lim, nullptr) == 0;
	}
#endif

	auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
	int status = 0;
	for (;;) {
		pid_t done = waitpid(pid, &status, WNOHANG);
		if (done == pid) break;
		if (done < 0) {
			result.error = "waitpid nie powiodło się";
			return result;
		}
		if (std::chrono::steady_clock::now() >= deadline) {
			kill(pid, SIGKILL);
			waitpid(pid, &status, 0);
			result.timed_out = true;
			return result;
		}
		std::this_thread::sleep_for(std::chrono::milliseconds(5));
	}
	if (WIFSIGNALED(status)) {
		result.crashed = true;
		result.signal = WTERMSIG(status);
	} else if (WIFEXITED(status)) {
		result.exit_code = WEXITSTATUS(status);
		// exec nie powiódł się w potomku (posix_spawn zwraca wtedy 127 przez glibc)
	}
	return result;
}

struct WorkerProcess::Impl {
	pid_t pid = -1;
	int in_fd = -1, out_fd = -1;
	bool reaped = false;
};

WorkerProcess::~WorkerProcess() { kill_and_reset(); }

bool WorkerProcess::start(const std::filesystem::path& exe, const std::vector<std::string>& args, std::uint64_t memory_limit_bytes) {
	kill_and_reset();
	signal(SIGPIPE, SIG_IGN); // zapis do zamkniętego potoku ma zwrócić błąd, nie zabić procesu
	int to_child[2], from_child[2];
	if (pipe(to_child) != 0) return false;
	if (pipe(from_child) != 0) {
		close(to_child[0]);
		close(to_child[1]);
		return false;
	}
	posix_spawn_file_actions_t actions;
	posix_spawn_file_actions_init(&actions);
	posix_spawn_file_actions_adddup2(&actions, to_child[0], STDIN_FILENO);
	posix_spawn_file_actions_adddup2(&actions, from_child[1], STDOUT_FILENO);
	posix_spawn_file_actions_addopen(&actions, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
	for (int fd : {to_child[0], to_child[1], from_child[0], from_child[1]}) posix_spawn_file_actions_addclose(&actions, fd);
	std::string exe_s = exe.string();
	std::vector<std::string> storage {exe_s};
	for (auto const& a : args) storage.push_back(a);
	std::vector<char*> argv;
	for (auto& x : storage) argv.push_back(x.data());
	argv.push_back(nullptr);
	pid_t pid = 0;
	int rc = posix_spawn(&pid, exe_s.c_str(), &actions, nullptr, argv.data(), environ);
	posix_spawn_file_actions_destroy(&actions);
	close(to_child[0]);
	close(from_child[1]);
	if (rc != 0) {
		close(to_child[1]);
		close(from_child[0]);
		return false;
	}
#if defined(__linux__)
	if (memory_limit_bytes) {
		struct rlimit lim {};
		lim.rlim_cur = lim.rlim_max = static_cast<rlim_t>(memory_limit_bytes);
		(void) prlimit(pid, RLIMIT_AS, &lim, nullptr);
	}
#else
	(void) memory_limit_bytes;
#endif
	fcntl(to_child[1], F_SETFD, FD_CLOEXEC);
	fcntl(from_child[0], F_SETFD, FD_CLOEXEC);
	impl_ = new Impl;
	impl_->pid = pid;
	impl_->in_fd = to_child[1];
	impl_->out_fd = from_child[0];
	buffer_.clear();
	exit_description_.clear();
	return true;
}

bool WorkerProcess::write_line(const std::string& line) {
	if (!impl_) return false;
	std::string data = line + "\n";
	size_t off = 0;
	while (off < data.size()) {
		ssize_t n = write(impl_->in_fd, data.data() + off, data.size() - off);
		if (n < 0) {
			if (errno == EINTR) continue;
			return false;
		}
		off += static_cast<size_t>(n);
	}
	return true;
}

WorkerProcess::ReadStatus WorkerProcess::read_line(std::string& out, unsigned timeout_ms) {
	if (!impl_) return ReadStatus::Closed;
	auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout_ms);
	for (;;) {
		if (auto nl = buffer_.find('\n'); nl != std::string::npos) {
			out = buffer_.substr(0, nl);
			buffer_.erase(0, nl + 1);
			if (!out.empty() && out.back() == '\r') out.pop_back();
			return ReadStatus::Line;
		}
		auto now = std::chrono::steady_clock::now();
		if (now >= deadline) return ReadStatus::Timeout;
		int wait_ms = static_cast<int>(std::chrono::duration_cast<std::chrono::milliseconds>(deadline - now).count());
		struct pollfd pfd {impl_->out_fd, POLLIN, 0};
		int pr = poll(&pfd, 1, std::min(wait_ms, 100));
		if (pr < 0 && errno != EINTR) return ReadStatus::Closed;
		if (pr > 0) {
			char chunk[65536];
			ssize_t n = read(impl_->out_fd, chunk, sizeof chunk);
			if (n > 0) {
				buffer_.append(chunk, static_cast<size_t>(n));
				continue;
			}
			if (n == 0 || (n < 0 && errno != EINTR)) {
				int status = 0;
				if (waitpid(impl_->pid, &status, 0) == impl_->pid) {
					impl_->reaped = true;
					if (WIFSIGNALED(status)) exit_description_ = "crashed signal " + std::to_string(WTERMSIG(status));
					else if (WIFEXITED(status)) exit_description_ = "exit code " + std::to_string(WEXITSTATUS(status));
				}
				return ReadStatus::Closed;
			}
		}
	}
}

bool WorkerProcess::alive() {
	if (!impl_ || impl_->reaped) return false;
	int status = 0;
	pid_t r = waitpid(impl_->pid, &status, WNOHANG);
	if (r == impl_->pid) {
		impl_->reaped = true;
		return false;
	}
	return r == 0;
}

void WorkerProcess::kill_and_reset() {
	if (!impl_) return;
	if (!impl_->reaped) {
		::kill(impl_->pid, SIGKILL);
		int status = 0;
		waitpid(impl_->pid, &status, 0);
	}
	close(impl_->in_fd);
	close(impl_->out_fd);
	delete impl_;
	impl_ = nullptr;
	buffer_.clear();
}

std::filesystem::path current_executable_path() {
	std::error_code ec;
	auto p = std::filesystem::read_symlink("/proc/self/exe", ec);
	return ec ? std::filesystem::path() : p;
}

#endif

unsigned scaled_timeout_ms(unsigned base_ms, const std::filesystem::path& file) {
	std::error_code ec;
	const auto size = std::filesystem::file_size(file, ec);
	if (ec || size <= (10u << 20)) return base_ms;
	return base_ms + static_cast<unsigned>((std::min<std::uintmax_t>(size, 1u << 30) - (10u << 20)) >> 20) * 4000u;
}

} // namespace zenbridge::offline
