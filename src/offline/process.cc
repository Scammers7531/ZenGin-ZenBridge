#include "offline/process.hh"

#include <chrono>
#include <thread>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <fcntl.h>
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

std::filesystem::path current_executable_path() {
	std::error_code ec;
	auto p = std::filesystem::read_symlink("/proc/self/exe", ec);
	return ec ? std::filesystem::path() : p;
}

#endif

} // namespace zenbridge::offline
