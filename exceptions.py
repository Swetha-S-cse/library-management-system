"""
Custom exceptions for the Library Management System.

Keeping these as distinct classes (instead of raising generic
Exception/ValueError everywhere) lets the Flask routes catch specific
failure modes and show the user a precise, friendly message instead
of a stack trace.
"""


class LibraryError(Exception):
    """Base class for all library-specific errors."""
    pass


class InvalidDataError(LibraryError):
    """Raised when user-submitted form data fails validation."""
    pass


class DuplicateISBNError(LibraryError):
    """Raised when a book with the same ISBN already exists."""
    pass


class DuplicateEmailError(LibraryError):
    """Raised when a member with the same email already exists."""
    pass


class BookNotFoundError(LibraryError):
    """Raised when a requested book id does not exist."""
    pass


class MemberNotFoundError(LibraryError):
    """Raised when a requested member id does not exist."""
    pass


class IssueNotFoundError(LibraryError):
    """Raised when a requested issue record id does not exist."""
    pass


class BookNotAvailableError(LibraryError):
    """Raised when trying to issue a book with zero available copies."""
    pass


class MemberLimitExceededError(LibraryError):
    """Raised when a member already has the maximum number of books out."""
    pass


class BookAlreadyReturnedError(LibraryError):
    """Raised when trying to return a book that was already returned."""
    pass


class BookHasActiveIssuesError(LibraryError):
    """Raised when trying to delete a book that is currently issued out."""
    pass


class MemberHasActiveIssuesError(LibraryError):
    """Raised when trying to delete a member who has books issued out."""
    pass
