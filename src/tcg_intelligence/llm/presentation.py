"""Deterministic, local evidence views. No model or storage access."""

from .analytics import MonitorResult, Result

DEFINITIONS = {
    "penetration_rate": (
        "Share of set-assessable decks using this set",
        "Part des decks évaluables contenant cette série",
    ),
    "usage_share": (
        "Share of known-set copies from this set",
        "Part des exemplaires de cette série parmi les séries identifiées",
    ),
    "top5_concentration": (
        "Share of assessable copies in this set from its five most used printings",
        "Part des exemplaires évaluables des cinq impressions les plus jouées de cette série",
    ),
    "inclusion_rate": (
        "Share of printing-assessable decks using this printing",
        "Part des decks évaluables contenant cette impression",
    ),
    "total_copies": (
        "Copies played in eligible decks",
        "Exemplaires joués dans les decks admissibles",
    ),
    "mean_copies_per_including_deck": (
        "Mean copies among decks including this printing",
        "Nombre moyen d’exemplaires par deck contenant cette impression",
    ),
}
UNITS = {
    "proportion": ("proportion", "proportion"),
    "copies": ("copies", "exemplaires"),
    "copies_per_deck": ("copies per including deck", "exemplaires par deck concerné"),
}


def render(result: Result, fr: bool = False) -> dict:
    """Preserve raw units, row order and nulls, including undefined residuals."""
    view = legacy_view(result, fr)
    view["title"] = view.pop("interpretation")
    view.update(
        language="fr" if fr else "en",
        definition=DEFINITIONS[result.metric][fr],
        unit_label=UNITS[result.unit][fr],
        metric_id=result.metric_id,
        status=result.status,
        filters=result.filters.copy(),
        coverage=[c.model_dump() for c in result.coverage],
        provenance=result.model_dump(
            include={
                "execution_id",
                "tool",
                "version",
                "dataset",
                "acquisition",
                "batch_id",
                "evaluation_sha256",
            }
        ),
        details=result.model_dump(
            include={k for k in ("growth", "forecast", "anomaly") if getattr(result, k) is not None}
        ),
        source_limitations=result.limitations,
    )
    if result.anomaly:
        view["details"]["anomaly"]["threshold"] = (
            result.threshold if isinstance(result, MonitorResult) else None
        )
    if result.forecast and result.forecast.target_week != result.filters["target_week"] and fr:
        view["limitations"] += (
            " La cible demandée est absente. Les métadonnées concernent la cible archivée."
        )
    if result.filters.get("mode") == "time_series":
        view["title"] = ("Observed time series", "Série chronologique observée")[fr]
    if result.filters.get("mode") == "ranking":
        for rank, row in enumerate(view["facts"], 1):
            row["rank"] = rank
    view["lines"] = _lines(view, fr)
    return view


def _lines(view: dict, fr: bool) -> list[str]:
    """Format evidence in source units without deriving any KPI."""
    missing = ("unavailable", "indisponible")[fr]
    translations = {
        "available": "disponible",
        "unavailable": "indisponible",
        "undefined": "non défini",
        "sufficient": "suffisante",
        "insufficient": "insuffisante",
        "missing": "absente",
        "unquantified": "non quantifiée",
        "adoption anomaly": "anomalie d’adoption",
        "missing observation": "observation absente",
        "insufficient evidence": "données insuffisantes",
        "insufficient current coverage": "couverture actuelle insuffisante",
        "insufficient historical evidence": "historique insuffisant",
    }

    def label_for(value: str) -> str:
        return translations.get(value, value) if fr else value

    def show(value: object) -> str:
        return missing if value is None else str(value)

    lines = [view["title"], f"{view['metric_id']} · {view['definition']}"]
    for row in view["facts"]:
        label = row["set_code"]
        if row["collector_number"] is not None:
            label += " " + row["collector_number"]
        if "rank" in row:
            label = f"{row['rank']}. {label}"
        value = show(row["value"])
        if row["value"] is not None:
            value += " " + view["unit_label"]
        lines.append(
            f"{label} [{row['start']}, {row['end_exclusive']}) UTC · {value} ({label_for(row['status'])})"
        )
    if not view["facts"]:
        lines.append(missing)
    details = view["details"]
    if "growth" in details:
        growth = details["growth"]

        def points(value: float | None) -> str:
            return missing if value is None else f"{value:+.6f} pp"

        lines.append(("Net change", "Variation nette")[fr] + " · " + points(growth["change_pp"]))
        lines.extend(
            f"{item['collector_number']} · {points(item['contribution_pp'])}"
            for item in growth["contributors"]
        )
        lines.append(("Other Cards", "Autres cartes")[fr] + " · " + points(growth["other_pp"]))
    if "forecast" in details:
        f = details["forecast"]
        lines.append(
            f"{f['method']} · {f['forecast_origin']} → {f['target_week']} · {label_for(f['uncertainty'])}"
        )
    if "anomaly" in details:
        a = details["anomaly"]
        threshold = ("threshold", "seuil")[fr]
        flag = (
            {"normal": "normal", "flagged": "signalé", "unassessable": "non évaluable"}[
                a["assessment"]
            ]
            if fr
            else a["assessment"]
        )
        lines.append(
            f"{a['method']} · {flag} · score {show(a['score'])} · {threshold} {show(a['threshold'])}"
        )
    for sample in view["coverage"]:
        events, decks = ("tournois", "decks admissibles") if fr else ("events", "eligible decks")
        lines.append(
            f"{sample['events']} {events} · {sample['eligible_decks']} {decks} · {label_for(sample['status'])}"
        )
    return [*lines, view["limitations"], view["reference"]]


def french_limit(result: Result) -> str:
    if result.forecast:
        return "Prévision synthétique archivée, sans garantie de résultat."
    if result.anomaly:
        return "Le score de la série ne représente pas une probabilité."
    if result.growth:
        return "Les contributions ne démontrent aucun lien de causalité."
    return (
        "Usage observé en compétition uniquement. Aucune conclusion sur les ventes ou les stocks."
    )


def category(result: Result) -> str:
    kind = "observation"
    if result.status in (
        "unavailable",
        "undefined",
        "insufficient evidence",
        "missing observation",
    ):
        kind = "unavailable"
    elif result.forecast:
        kind = "forecast"
    elif result.anomaly:
        kind = "anomaly"
    elif result.growth:
        kind = "growth"
    elif result.filters.get("mode") == "ranking":
        kind = "ranking"
    return kind


def legacy_view(result: Result, fr: bool = False) -> dict:
    kind = category(result)
    labels = {
        "observation": ("Observed competitive usage", "Utilisation observée en compétition"),
        "ranking": (
            "Ranking within the selected population",
            "Classement dans la population sélectionnée",
        ),
        "growth": (
            "Signed usage share contributions in percentage points",
            "Contributions à la variation en points de pourcentage",
        ),
        "forecast": ("Frozen synthetic estimate", "Estimation synthétique archivée"),
        "anomaly": ("Historical set assessment", "Évaluation historique de la série"),
        "unavailable": ("Evidence unavailable", "Données indisponibles"),
    }
    return {
        "facts": [r.model_dump() for r in result.rows],
        "metric": result.metric,
        "unit": result.unit,
        "interpretation": labels[kind][fr],
        "limitations": french_limit(result) if fr else result.limitations,
        "reference": result.execution_id,
        "details": result.model_dump(include={"forecast", "growth", "anomaly"}, exclude_none=True),
    }
