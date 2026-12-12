// ZenBridge – interfejs integracyjny backendu (offline i przyszły natywny).
// Backend przyjmuje żądania JSON (protokół 1) i zwraca odpowiedzi tej samej postaci. Kontrakt: docs/NATIVE_BACKEND_CONTRACT.md.
// Zestaw zgodności (run_conformance) sprawdza minimum wymagane od każdego backendu; backend natywny uruchamia go na własnej
// implementacji IBackend i dodatkowo implementuje polecenia zarezerwowane (podgląd 3D, kamera, zaznaczanie w widoku, zrzuty).
#pragma once

#include "offline/command_api.hh"

#include <nlohmann/json.hpp>

#include <filesystem>
#include <memory>
#include <string>
#include <string_view>

namespace zenbridge::offline {

class IBackend {
public:
	virtual ~IBackend() = default;
	/// Nazwa backendu: "offline" albo "native".
	[[nodiscard]] virtual std::string name() const = 0;
	/// Wykonuje jedno żądanie {"command", "params", opcjonalnie "id", "protocol"}; zawsze zwraca obiekt odpowiedzi
	/// ({"ok":true,"result":...} albo {"ok":false,"error":{"code","message","details"}}), nigdy nie zgłasza wyjątku.
	virtual nlohmann::json execute(const nlohmann::json& request) = 0;
	/// Wykaz poleceń ({"commands":[{name, description, params, experimental, requires_edit_session}], "protocol", "api_version"}).
	[[nodiscard]] virtual nlohmann::json catalog() const = 0;
	[[nodiscard]] bool supports(const std::string& command) const;
};

/// Adapter backendu offline (CommandApi).
class OfflineBackend final : public IBackend {
public:
	OfflineBackend() = default;
	explicit OfflineBackend(std::filesystem::path verifier) { api_.set_verifier_path(std::move(verifier)); }
	[[nodiscard]] std::string name() const override { return "offline"; }
	nlohmann::json execute(const nlohmann::json& request) override { return api_.execute(request); }
	[[nodiscard]] nlohmann::json catalog() const override { return api_.catalog(); }
	CommandApi& api() { return api_; }

private:
	CommandApi api_;
};

/// Zestaw zgodności: lista kontroli {name, ok, detail}. world_path: plik .ZEN do próby otwarcia/podsumowania/zamknięcia
/// (pusty = pomiń kontrole świata). expect_native=true wymaga, aby polecenia zarezerwowane były zaimplementowane;
/// false wymaga, aby zwracały błąd unsupported_by_backend (tak robi backend offline).
[[nodiscard]] nlohmann::json run_conformance(IBackend& backend, const std::filesystem::path& world_path, bool expect_native);

/// Porównuje wyniki dwóch backendów dla tego samego skryptu żądań na tym samym świecie (odczyt, edycja, undo/redo, błędy).
/// Zwraca {ok, steps, differences:[{step, command, a, b}]}; różnice w kodach błędów i wynikach są zgłaszane, nie ukrywane.
[[nodiscard]] nlohmann::json compare_backends(IBackend& a, IBackend& b, const std::filesystem::path& world_path);

} // namespace zenbridge::offline
