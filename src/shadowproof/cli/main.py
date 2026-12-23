"""Typer + Rich CLI entrypoint for SHADOWPROOF."""

import json
import os
from pathlib import Path
import tempfile
from typing import Optional

from rich.console import Console
from rich.table import Table
import typer

from shadowproof.core.config import load_dotenv_safe
from shadowproof.core.engine import _safe_extract_zip, audit_directory, verify_bundle
from shadowproof.core.profiles import list_profiles
from shadowproof.crypto.bundle import export_spbundle
from shadowproof.crypto.signing import Ed25519Signer
from shadowproof.report.pdf import generate_pdf_report

load_dotenv_safe()

app = typer.Typer(
    name="shadowproof",
    help="SHADOWPROOF: Deterministic forensic screening engine for environmental & OSINT evidence.",
    no_args_is_help=True,
)
profiles_app = typer.Typer(help="Inspect available forensic domain profiles.")
app.add_typer(profiles_app, name="profiles")

console = Console()


@app.command("audit")
def cmd_audit(
    path: Path = typer.Argument(..., help="Path to claim directory or .zip bundle."),
    profile: str = typer.Option("ewaste_cpcb_in", "--profile", "-p", help="Domain profile ID."),
    offline: bool = typer.Option(True, "--offline/--online", help="Run strictly offline (default: offline)."),
    pdf_out: Optional[Path] = typer.Option(None, "--pdf", help="Optional output path for PDF report."),
    bundle_out: Optional[Path] = typer.Option(None, "--bundle", help="Optional output path for .spbundle.zip."),
    include_evidence: bool = typer.Option(False, "--include-evidence", help="Embed raw evidence files inside .spbundle.zip."),
    sign_key: Optional[Path] = typer.Option(None, "--sign-key", help="Optional Ed25519 private key PEM for signing."),
    json_out: bool = typer.Option(False, "--json", help="Print full CaseReport JSON to stdout."),
    fail_on: Optional[str] = typer.Option(None, "--fail-on", help="Exit non-zero if band >= 'high' or 'review'."),
):
    """Audit a claim bundle directory or .zip file."""
    if fail_on and fail_on.strip().lower() not in ("high", "review"):
        console.print(f"[red]Invalid --fail-on value '{fail_on}'. Choose 'high' or 'review'.[/red]")
        raise typer.Exit(code=1)

    os.environ["OFFLINE_MODE"] = "true" if offline else "false"

    try:
        report = audit_directory(path=path, offline=offline, profile_id=profile)
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1)
    report_dict = report.model_dump(mode="json")

    pubkey_pem: bytes | None = None
    if sign_key:
        signer = Ed25519Signer.from_pem_file(sign_key)
        sig = signer.sign_hash(report.report_hash, canon_version=report.canon_version or "jcs-rfc8785-v1")
        report.signature = sig
        report_dict["signature"] = sig.model_dump(mode="json")
        pubkey_pem = signer.public_pem()

    pdf_bytes: bytes | None = None
    if pdf_out or bundle_out:
        pdf_bytes = generate_pdf_report(report_dict)
    if pdf_out and pdf_bytes is not None:
        pdf_out.parent.mkdir(parents=True, exist_ok=True)
        pdf_out.write_bytes(pdf_bytes)

    if bundle_out and pdf_bytes is not None:
        if include_evidence and path.is_file() and path.suffix.lower() == ".zip":
            with tempfile.TemporaryDirectory() as tmp_ev:
                extract_dir = Path(tmp_ev)
                _safe_extract_zip(path, extract_dir)
                source_dir = extract_dir
                if not (extract_dir / "case.json").exists():
                    subdirs = [d for d in extract_dir.iterdir() if d.is_dir() and d.name != "__MACOSX"]
                    if len(subdirs) == 1:
                        source_dir = subdirs[0]
                ev_paths = {ev.filename: source_dir / ev.filename for ev in report.evidence if (source_dir / ev.filename).exists()}
                bundle_bytes = export_spbundle(
                    report_dict,
                    pdf_bytes,
                    pubkey_pem=pubkey_pem,
                    evidence_paths=ev_paths,
                    include_evidence=True,
                )
        else:
            ev_paths = {}
            if include_evidence and path.is_dir():
                for ev in report.evidence:
                    cand = path / ev.filename
                    if cand.exists():
                        ev_paths[ev.filename] = cand
            bundle_bytes = export_spbundle(
                report_dict,
                pdf_bytes,
                pubkey_pem=pubkey_pem,
                evidence_paths=ev_paths if include_evidence else None,
                include_evidence=include_evidence,
            )
        bundle_out.parent.mkdir(parents=True, exist_ok=True)
        bundle_out.write_bytes(bundle_bytes)

    if json_out:
        typer.echo(json.dumps(report_dict, indent=2, ensure_ascii=False))
    else:
        table = Table(title=f"SHADOWPROOF Audit: {report.case.name} ({report.band})")
        table.add_column("Check", style="cyan", no_wrap=True)
        table.add_column("Status", style="bold")
        table.add_column("Evidence")
        table.add_column("Title")
        for r in report.results:
            color = {"fail": "red", "warn": "yellow", "pass": "green", "info": "blue"}.get(r.status, "white")
            table.add_row(r.id, f"[{color}]{r.status.upper()}[/{color}]", ", ".join(r.evidence_ids) or "case", r.title)
        console.print(table)
        console.print(
            f"Band: [bold]{report.band}[/bold] ({report.band_label}) | "
            f"Material inconsistencies: {report.material_inconsistencies} | "
            f"Warnings: {report.warnings} | Hash: {report.report_hash[:16]}..."
        )

    if fail_on:
        target = fail_on.strip().lower()
        if target == "high" and report.band == "HIGH":
            raise typer.Exit(code=2)
        if target == "review" and report.band in ("HIGH", "REVIEW"):
            raise typer.Exit(code=1)


@app.command("verify")
def cmd_verify(
    target: Path = typer.Argument(..., help="Path to report.json or .spbundle.zip."),
    pubkey: Optional[Path] = typer.Option(None, "--pubkey", help="Trusted Ed25519 public key PEM."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON result."),
):
    """Verify integrity and Ed25519 signature of a report or .spbundle.zip."""
    res = verify_bundle(target, trusted_pubkey_pem=pubkey)
    if json_out:
        typer.echo(json.dumps(res, indent=2))
    else:
        status = "[green]VALID[/green]" if res.get("ok") else "[red]INVALID[/red]"
        console.print(f"Verification: {status} | Hash: {res.get('report_hash', '')}")
        if res.get("errors"):
            for err in res["errors"]:
                console.print(f"  - [red]{err}[/red]")
    if not res.get("ok"):
        raise typer.Exit(code=1)


@app.command("serve")
def cmd_serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host."),
    port: int = typer.Option(8000, "--port", help="Bind port."),
    reload: bool = typer.Option(False, "--reload", help="Enable auto-reload."),
):
    """Launch the SHADOWPROOF FastAPI workstation server."""
    import uvicorn

    uvicorn.run("shadowproof.api.main:app", host=host, port=port, reload=reload)


@app.command("keygen")
def cmd_keygen(
    out: Path = typer.Option(Path("./keys"), "--out", "-o", help="Output directory for Ed25519 keypair."),
    name: str = typer.Option("shadowproof", "--name", help="Key filename prefix."),
):
    """Generate an Ed25519 signing keypair."""
    priv, pub, fp = Ed25519Signer.generate_keypair_files(out, name=name)
    console.print(f"Generated Ed25519 keypair:\n  Private: {priv}\n  Public:  {pub}\n  Fingerprint: {fp}")


@profiles_app.command("list")
def cmd_profiles_list():
    """List available domain audit profiles."""
    profs = list_profiles()
    table = Table(title="SHADOWPROOF Domain Profiles")
    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Jurisdiction")
    table.add_column("Checks")
    for p in profs:
        table.add_row(p.profile_id, p.display_name, p.jurisdiction, str(len(p.enabled_checks)))
    console.print(table)


@app.command("mcp")
def cmd_mcp():
    """Launch the SHADOWPROOF Model Context Protocol (MCP) stdio server."""
    from shadowproof.mcp.server import main as mcp_main

    mcp_main()


if __name__ == "__main__":
    app()
