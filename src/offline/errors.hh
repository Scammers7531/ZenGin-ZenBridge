// ZenBridge offline – ustrukturyzowane błędy interfejsu poleceń.
#pragma once

#include <nlohmann/json.hpp>

#include <stdexcept>
#include <string>
#include <utility>

namespace zenbridge::offline {

/// Błąd z kodem maszynowo czytelnym (np. "invalid_params", "no_edit_session").
class OfflineError : public std::runtime_error {
public:
	OfflineError(std::string code, std::string message, nlohmann::json details = nlohmann::json::object())
	    : std::runtime_error(message), code_(std::move(code)), details_(std::move(details)) {}

	[[nodiscard]] const std::string& code() const noexcept { return code_; }
	[[nodiscard]] const nlohmann::json& details() const noexcept { return details_; }

private:
	std::string code_;
	nlohmann::json details_;
};

} // namespace zenbridge::offline
