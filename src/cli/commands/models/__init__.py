"""``arc models`` — inspect, search, and download local GGUF models.

The top-level CLI (``cli.py``) registers this as ``app`` under the ``models``
group. Previously this module did not exist at all, so importing ``cli.py``
raised ``ModuleNotFoundError`` and no ARC command could run.
"""

from __future__ import annotations

from pathlib import Path

import questionary
import typer
from rich import box
from rich.table import Table

from src.cli.theme import arc_rule, arc_status, console
from src.util.models import (
    Model,
    QUANTS,
    download_gguf,
    download_gguf_file,
    get_model_store_dir,
    list_models,
    search_gguf_models,
)

app = typer.Typer(
    name="models",
    help="Download, search, and manage local GGUF models.",
    add_completion=False,
    no_args_is_help=True,
)


def _render_models(models: list[Model], title: str) -> None:
    if not models:
        console.print(arc_status("warn", "No models found."))
        return

    table = Table(box=box.SIMPLE, show_header=True, expand=True)
    table.add_column("Repository", style="arc.primary", no_wrap=True)
    table.add_column("Files", justify="right")
    table.add_column("Downloads", justify="right")
    table.add_column("Local path", overflow="fold")

    for model in models:
        table.add_row(
            model.repo_id,
            str(len(model.files)),
            f"{model.downloads:,}" if model.downloads else "-",
            str(model.local_path) if model.local_path else "-",
        )

    console.print(arc_rule(title))
    console.print(table)


@app.command("list")
def list_local() -> None:
    """List GGUF models already present in the local model store."""
    _render_models(list_models(), "Local models")
    console.print(arc_status("info", f"Store: {get_model_store_dir()}"))


@app.command("search")
def search(
    query: str = typer.Argument(..., help="Hugging Face search query."),
    limit: int = typer.Option(10, "--limit", "-n", min=1, max=100),
) -> None:
    """Search Hugging Face for repositories that publish GGUF weights."""
    with console.status("Searching Hugging Face..."):
        models = search_gguf_models(query, limit=limit)

    _render_models(models, f"Search: {query}")


@app.command("download")
def download(
    repo_id: str = typer.Argument(..., help="Repository id, e.g. bartowski/Foo-GGUF."),
    quant: str = typer.Option(
        QUANTS.Q4_K_M.value, "--quant", "-q", help="Quantisation tag to fetch."
    ),
    file: str | None = typer.Option(
        None, "--file", "-f", help="Download one exact file instead of a quant."
    ),
    out_dir: Path | None = typer.Option(
        None, "--out", help="Override the local model store directory."
    ),
) -> None:
    """Download GGUF weights into the model store."""
    try:
        with console.status(f"Downloading {repo_id}..."):
            if file:
                path = download_gguf_file(repo_id, file, out_dir=out_dir)
            else:
                path = download_gguf(repo_id, quant, out_dir=out_dir)
    except Exception as exc:
        console.print(arc_status("error", f"Download failed: {exc}"))
        raise typer.Exit(1) from exc

    console.print(arc_status("ok", f"Saved to {path}"))


@app.command("remove")
def remove(
    repo_id: str = typer.Argument(..., help="Repository id to delete locally."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation."),
) -> None:
    """Delete a downloaded model directory from the local store."""
    store = get_model_store_dir()
    target = store / repo_id.replace("/", "__")

    if not target.exists():
        console.print(arc_status("warn", f"Not installed: {repo_id}"))
        raise typer.Exit(1)

    if not yes and not questionary.confirm(f"Delete {target}?", default=False).ask():
        console.print(arc_status("info", "Aborted."))
        raise typer.Exit()

    for child in sorted(target.rglob("*"), reverse=True):
        if child.is_file():
            child.unlink()
        elif child.is_dir():
            child.rmdir()
    target.rmdir()

    console.print(arc_status("ok", f"Deleted {repo_id}"))
