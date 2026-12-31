"""The home page: the notice, the request cards and the table of the requests, in an area that reloads itself."""

from datetime import datetime

from redberry_webkit.framework import (
    AppContext,
    BannerKind,
    Card,
    Cell,
    Column,
    Component,
    PageRequest,
    PageResponse,
    StatusKind,
    Tone,
    ui,
)

_DEFAULT_SECONDS = 5


def register(ctx: AppContext) -> None:
    """Declare the home page and the route of its live area."""
    ctx.page("/", "Home", "home", _show).get("/live", _refresh)


async def _show(req: PageRequest) -> PageResponse:
    notice = req.config.get("HOME_NOTICE", "").strip()
    if notice:
        return req.render(ui.title(req.app_name), ui.banner(BannerKind.INFO, notice), await _live_area(req))
    return req.render(ui.title(req.app_name), await _live_area(req))


async def _refresh(req: PageRequest) -> PageResponse:
    return req.fragment(await _live_area(req))


async def _live_area(req: PageRequest) -> Component:
    stats = await req.metrics.get_stats(24)
    history = await req.metrics.get_history(20)
    rows = [
        [
            Cell.text(datetime.fromtimestamp(record.timestamp, req.timezone).strftime("%d/%m/%Y %H:%M:%S")),
            Cell.text(str((record.extra or {}).get("path", ""))),
            Cell.text(str((record.extra or {}).get("client_ip", ""))),
            Cell.muted(str((record.extra or {}).get("user_agent", ""))),
            Cell.number(f"{record.duration_s * 1000:.1f}"),
            Cell.status(StatusKind.OK, "OK")
            if record.status == "ok"
            else Cell.status(StatusKind.ERR, "Errore", record.error_message or "Richiesta fallita"),
        ]
        for record in history
    ]
    seconds = max(2, min(3600, req.config.get_int("REFRESH_INTERVAL", _DEFAULT_SECONDS)))
    return req.live(
        seconds,
        "/live",
        ui.cards(
            Card("Richieste 24h", str(stats["total_requests"]), Tone.PRIMARY),
            Card("Riuscite", str(stats["ok_requests"]), Tone.POSITIVE),
            Card("Errori", str(stats["error_requests"]), Tone.NEGATIVE),
        ),
        ui.section(
            "Richieste ricevute",
            ui.table(
                [
                    Column.left("Ora"),
                    Column.left("Percorso"),
                    Column.left("IP"),
                    Column.left("User agent"),
                    Column.right_aligned("Durata (ms)"),
                    Column.left("Esito"),
                ],
                rows,
            ),
        ),
    )
