class Conflict(Exception):
    def __init__(self, message: str, **state):
        self.message = message
        self.state = state
        super().__init__(message)
