"""Typer command line for seo_optimize."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from seo_optimize import __version__
from seo_optimize.domain import spec
from seo_optimize.domain.engine import (
    AlreadyConfirmedError,
    CaseValidationError,
    EditRejectedError,
    TamperError,
    apply_edits,
    build_draft,
    confirm_report,
    load_case,
    run_report,
)
from seo_optimize.domain.gate import GateFailure
from seo_optimize.domain.model import ModelConfigError, ModelOutputError, ModelTimeoutError
from seo_optimize.domain.store import Store

app = typer.Typer(help="SEO 优化：按页面与目标查询产出可核对的标题正文修订")
console = Console()

EXIT_INPUT = 2
EXIT_CONFIG = 3
EXIT_TIMEOUT = 4
EXIT_OUTPUT = 5
EXIT_EDIT = 6
EXIT_MISSING = 7
EXIT_LOCKED = 8


def _fail(code: int, message: str) -> None:
    console.print(f"[red]{message}[/red]")
    raise typer.Exit(code)


@app.command()
def intake(
    input_path: Annotated[Path, typer.Option("--input", "-i", exists=True, dir_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o", dir_okay=False)],
) -> None:
    """Validate a case and write a model-pending draft with measured facts."""
    try:
        case = load_case(input_path)
        draft = build_draft(case)
    except (CaseValidationError, json.JSONDecodeError, OSError) as exc:
        _fail(EXIT_INPUT, f"输入无效：{exc}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    console.print(f"[green]已写出草稿：{out}[/green]")
    console.print("状态：model_pending（硬事实已测算，尚未调用模型）")


@app.command()
def run(
    input_path: Annotated[Path, typer.Option("--input", "-i", exists=True, dir_okay=False)],
    db: Annotated[Path | None, typer.Option("--db", dir_okay=False)] = None,
) -> None:
    """Call the runtime model once and gate the revision."""
    try:
        case = load_case(input_path)
        store = Store(db)
    except (CaseValidationError, json.JSONDecodeError, OSError) as exc:
        _fail(EXIT_INPUT, f"输入无效：{exc}")
    try:
        record = run_report(case, store)
    except GateFailure as exc:
        for item in exc.gates:
            if not item["passed"]:
                console.print(f"[red]{item['gate']}[/red] {item['note']}")
        _fail(EXIT_OUTPUT, "模型输出未通过门禁，已退回")
    except ModelConfigError as exc:
        _fail(EXIT_CONFIG, f"模型未配置：{exc}")
    except ModelTimeoutError as exc:
        _fail(EXIT_TIMEOUT, f"模型超时：{exc}")
    except ModelOutputError as exc:
        _fail(EXIT_OUTPUT, f"模型输出非法：{exc}")
    finally:
        store.close()
    console.print(f"[green]{record['report_id']}[/green] 版本 {record['version']}")
    console.print(
        f"标题 {record['title_chars']} 字，正文 {record['body_chars']} 字，"
        f"覆盖 {record['coverage_after']}/{record['facts']['counts']['queries']} 条，"
        f"门禁 {record['gates_passed']}/{record['gates_total']}"
    )


@app.command()
def show(
    report_id: Annotated[str, typer.Argument()],
    db: Annotated[Path | None, typer.Option("--db", dir_okay=False)] = None,
) -> None:
    """Print a stored comparison sheet."""
    store = Store(db)
    try:
        record = store.get(report_id)
    finally:
        store.close()
    if record is None:
        _fail(EXIT_MISSING, f"找不到报告：{report_id}")
    typer.echo(record["report"])


@app.command()
def export(
    report_id: Annotated[str, typer.Argument()],
    out: Annotated[Path, typer.Option("--out", "-o", dir_okay=False)],
    fmt: Annotated[str, typer.Option("--format", "-f")] = "md",
    db: Annotated[Path | None, typer.Option("--db", dir_okay=False)] = None,
) -> None:
    """Export the sheet (md) or the publish-ready revision (txt)."""
    if fmt not in ("md", "txt"):
        _fail(EXIT_INPUT, "format 只支持 md 或 txt")
    store = Store(db)
    try:
        record = store.get(report_id)
    finally:
        store.close()
    if record is None:
        _fail(EXIT_MISSING, f"找不到报告：{report_id}")
    body = record["report"] if fmt == "md" else record["revision"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding="utf-8")
    console.print(f"[green]已导出 {fmt}：{out}[/green]")


@app.command()
def revise(
    report_id: Annotated[str, typer.Argument()],
    edits: Annotated[Path, typer.Option("--edits", exists=True, dir_okay=False)],
    db: Annotated[Path | None, typer.Option("--db", dir_okay=False)] = None,
) -> None:
    """Apply manual edits and rerun every gate."""
    store = Store(db)
    try:
        patch = json.loads(edits.read_text(encoding="utf-8"))
        record = apply_edits(store, report_id, patch)
    except KeyError:
        _fail(EXIT_MISSING, f"找不到报告：{report_id}")
    except AlreadyConfirmedError as exc:
        _fail(EXIT_LOCKED, str(exc))
    except EditRejectedError as exc:
        for item in exc.gates:
            if not item["passed"]:
                console.print(f"[red]{item['gate']}[/red] {item['note']}")
        _fail(EXIT_EDIT, f"改稿被拒：{exc}")
    except json.JSONDecodeError as exc:
        _fail(EXIT_INPUT, f"改稿文件不是合法 JSON：{exc}")
    finally:
        store.close()
    console.print(f"[green]{record['report_id']}[/green] 版本 {record['version']}，门禁全部通过")


@app.command()
def confirm(
    report_id: Annotated[str, typer.Argument()],
    db: Annotated[Path | None, typer.Option("--db", dir_okay=False)] = None,
) -> None:
    """Lock a revision after proof and gate recheck."""
    store = Store(db)
    try:
        record = confirm_report(store, report_id)
    except KeyError:
        _fail(EXIT_MISSING, f"找不到报告：{report_id}")
    except (AlreadyConfirmedError, TamperError) as exc:
        _fail(EXIT_LOCKED, str(exc))
    except GateFailure as exc:
        _fail(EXIT_OUTPUT, f"门禁未通过：{exc}")
    finally:
        store.close()
    console.print(f"[green]已确认[/green] {record['report_id']}（{record['version']} 版）")


@app.command()
def history(
    limit: Annotated[int, typer.Option("--limit", "-n", min=1, max=200)] = 10,
    db: Annotated[Path | None, typer.Option("--db", dir_okay=False)] = None,
) -> None:
    """List recent revisions."""
    store = Store(db)
    try:
        rows = store.history(limit)
    finally:
        store.close()
    if not rows:
        console.print("暂无记录")
        return
    for row in rows:
        console.print(
            f"{row['report_id']} v{row['version']} {row['status']} "
            f"覆盖 {row['coverage_after']} 门禁 {row['gates_passed']}/{row['gates_total']} "
            f"{row['updated_at']}"
        )


@app.command()
def doctor() -> None:
    """Report package, sample and policy availability."""
    sample = Path(__file__).resolve().parents[2] / "examples" / "seo-optimize-case.json"
    console.print(f"package=seo_optimize version={__version__}")
    console.print(f"policy={spec.POLICY_VERSION} gates={len(spec.CHECK_LABELS)}")
    console.print(f"sample={'ok' if sample.exists() else 'missing'} path={sample}")
    if not sample.exists():
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
