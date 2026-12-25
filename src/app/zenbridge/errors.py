"""Błędy interfejsu ZenBridge. Każdy błąd ma stabilny `code` dla agentów i komunikat dla ludzi."""


class ZbError(Exception):
    def __init__(self, code, message, details=None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details or {}

    def to_json(self):
        return {"code": self.code, "message": self.message, "details": self.details}


class BackendLost(Exception):
    """Backend przestał odpowiadać albo utracił sesję. Wynik ostatniego polecenia jest nieznany."""


class EngineLost(Exception):
    """Proces silnika zakończył się albo wtyczka przestała odpowiadać. timed_out: proces działał do końca limitu czasu, więc ponowienie nic nie da."""

    def __init__(self, message, timed_out=False):
        super().__init__(message)
        self.timed_out = timed_out
