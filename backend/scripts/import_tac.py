"""Importa a base TAC completa (Osmocom + MoazEb) para o banco.

Uso:
    python scripts/import_tac.py [--limit N] [--dry-run] [--from-dir DIR]
    python -m scripts.import_tac            (a partir de backend/)

Fontes (download em tempo de execução; nada de CSV grande no repo):
  - Osmocom TAC Database — https://tacdb.osmocom.org/export/tacdb.csv
    (tenta HTTPS primeiro; o servidor fecha a conexão TLS em alguns
    proxies — nesse caso cai para o espelho HTTP) — CC-BY-SA 3.0
  - MoazEb tac-database — https://raw.githubusercontent.com/MoazEb/tac-database/main/tac_full.csv
    — MIT

Regras: Osmocom tem prioridade em conflitos; importação idempotente
(upsert por TAC); mostra progresso em log. Com --dry-run, só conta.
Com --from-dir, lê os arquivos locais osmocom.csv / moazeb.csv.
"""
import argparse
import csv
import logging
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.imei import merge_tac_maps, parse_moazeb_csv, parse_osmocom_csv  # noqa: E402
from app.models import TacDevice  # noqa: E402

log = logging.getLogger("import_tac")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

OSMOCOM_URLS = [
    "https://tacdb.osmocom.org/export/tacdb.csv",
    "http://tacdb.osmocom.org/export/tacdb.csv",
]
MOAZEB_URL = "https://raw.githubusercontent.com/MoazEb/tac-database/main/tac_full.csv"


def download(urls, dest: Path) -> Path:
    last_exc = None
    for url in urls if isinstance(urls, list) else [urls]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "oliveira-games-tac-import/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                dest.write_bytes(r.read())
            log.info("baixado %s (%d bytes)", url, dest.stat().st_size)
            return dest
        except Exception as exc:  # noqa: BLE001 - tenta a próxima URL
            log.warning("falhou %s: %s", url, exc)
            last_exc = exc
    raise RuntimeError(f"não foi possível baixar {urls}: {last_exc}")


def import_tac_files(db, osm_path: str, moa_path: str, limit: int | None = None,
                    dry_run: bool = False) -> dict:
    osm = parse_osmocom_csv(osm_path)
    moa = parse_moazeb_csv(moa_path)
    merged = merge_tac_maps(osm, moa)
    items = sorted(merged.items())
    if limit:
        items = items[:limit]
    stats = {"osmocom": len(osm), "moazeb": len(moa), "merged": len(merged),
             "imported": len(items), "dry_run": dry_run}
    log.info("osmocom=%d moazeb=%d merged=%d (osmocom vence conflitos)", **{k: v for k, v in stats.items() if k != "dry_run"})
    if dry_run:
        return stats
    for i, (tac, (brand, model, specs)) in enumerate(items, 1):
        row = db.query(TacDevice).filter(TacDevice.tac == tac).first()
        if row:
            row.brand, row.model, row.specs, row.source = (
                brand, model, specs, "osmocom" if tac in osm else "moazeb")
        else:
            db.add(TacDevice(tac=tac, brand=brand, model=model, specs=specs,
                             source="osmocom" if tac in osm else "moazeb"))
        if i % 50000 == 0:
            db.commit()
            log.info("... %d/%d", i, len(items))
    db.commit()
    log.info("importados %d TACs", len(items))
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description="Importa a base TAC (Osmocom + MoazEb).")
    ap.add_argument("--limit", type=int, default=None, help="importa só os N primeiros TACs")
    ap.add_argument("--dry-run", action="store_true", help="só baixa e conta, sem gravar")
    ap.add_argument("--from-dir", default=None, help="pasta com osmocom.csv e moazeb.csv (sem download)")
    args = ap.parse_args()
    workdir = Path(args.from_dir) if args.from_dir else Path("/tmp/oliveira-tac-import")
    workdir.mkdir(parents=True, exist_ok=True)
    osm_path, moa_path = workdir / "osmocom.csv", workdir / "moazeb.csv"
    if args.from_dir:
        if not osm_path.exists() or not moa_path.exists():
            raise SystemExit(f"arquivos não encontrados em {workdir}")
    else:
        download(OSMOCOM_URLS, osm_path)
        download(MOAZEB_URL, moa_path)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        stats = import_tac_files(db, str(osm_path), str(moa_path),
                                 limit=args.limit, dry_run=args.dry_run)
        print(stats)
    finally:
        db.close()


if __name__ == "__main__":
    main()
