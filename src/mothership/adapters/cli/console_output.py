"""Everything the CLI prints, in one consistent voice."""

from rich.console import Console
from rich.markup import escape


class ConsoleOutput:
    """Styled messages on stdout (progress) and stderr (problems).

    Both consoles soft-wrap: the terminal wraps long lines, so printed paths and commands
    stay copy-pasteable instead of being split by hard newlines at the console width.
    """

    def __init__(self, stdout: Console | None = None, stderr: Console | None = None) -> None:
        """Create the output.

        Args:
            stdout: Console for progress and results. Defaults to standard output.
            stderr: Console for warnings and errors. Defaults to standard error.
        """
        self._stdout = Console(soft_wrap=True) if stdout is None else stdout
        self._stderr = Console(stderr=True, soft_wrap=True) if stderr is None else stderr

    def info(self, message: str) -> None:
        """Print a plain message (Rich markup allowed).

        Args:
            message: The message.
        """
        self._stdout.print(message)

    def success(self, message: str) -> None:
        """Print a step that worked, with a green tick.

        Args:
            message: The message.
        """
        self._stdout.print(f"[green]✓ {message}[/green]")

    def warning(self, message: str) -> None:
        """Print a problem that does not stop the command, in yellow.

        Args:
            message: The message.
        """
        self._stderr.print(f"[yellow]! {message}[/yellow]")

    def error(self, message: str) -> None:
        """Print a problem that stops the command, in red.

        The message is plain text, not markup: error messages quote TOML tables such as
        `[tool.uv.workspace]`, which Rich would otherwise swallow as style tags.

        Args:
            message: The message.
        """
        self._stderr.print(f"[red]✗ {escape(message)}[/red]")

    def verbatim(self, text: str) -> None:
        """Print a tool's own output to stderr exactly as it is, without markup.

        Args:
            text: The output to pass through.
        """
        self._stderr.print(text, markup=False, highlight=False)
