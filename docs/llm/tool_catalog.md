# Phase 2.1.2 · Supervised access

All five adapters below retain V2 execution and analytical definitions. See [supported constraints](tool_contracts.md) for V4 planning and evidence checks.

# Phase 2.1.2a · Presentation for all adapters

The [renderer](../../src/tcg_intelligence/llm/presentation.py) accepts validated evidence independently of model interpretation. Set and card adoption keep every returned bucket or ranked row in source order, including identifiers and sample coverage. Growth keeps signed contributions and Other Cards. Forecasts preserve the requested interval separately from the stored target, method, selection and uncertainty. Monitoring retains the method flag, score, median and references. New single-question calls include the source threshold when available. [Tests](../../tests/test_llm_presentation.py) cover English, French, Unicode, missing values and failed interpretation. Business definitions and input contracts below are unchanged.

# Phase 2.1.1 · Simplified adoption inputs

Both V3 tools keep the same names, access restrictions, KPI definitions and typed evidence as [V2](tool_contracts.md). Examples are illustrative normalization pairs, independent of live inference. See [contract tests](../../tests/test_llm_ablation.py).

## query_set_adoption

Measure set penetration for F07 in the week of March 2, 2026. In French, « Quel était le taux de pénétration de F07 pendant la semaine du 2 mars 2026 ? »

```json
{
  "V3": {"metric":"penetration_rate","set_code":"F07","window":"2026-03-02"},
  "V2": {"metric":"penetration_rate","set_code":"F07","mode":"single_entity","start":"2026-03-02","end":"2026-03-09","period":"total","top":5}
}
```

For monthly or weekly series, supply a range and series. Never preselect a set for a set ranking.

## query_card_adoption

How many copies of F07 printing 007 were played in the latest week? In French, « Combien d’exemplaires de F07 numéro 007 ont été joués pendant la dernière semaine disponible ? »

```json
{
  "V3": {"metric":"total_copies","set_code":"F07","collector_number":"007","window":"latest_week"},
  "V2": {"metric":"total_copies","set_code":"F07","collector_number":"007","mode":"single_entity","start":"2026-03-30","end":"2026-04-06","period":"total","top":5}
}
```

For a ranking across F07 printings, omit collector_number and provide top. The model cannot preselect the winner. The other three tools use their unchanged V2 inputs.

# Production tool catalog · 2.0

All five adapters are implemented and read-only for verified fiction-2. See [shared contracts](tool_contracts.md) for mode rules, date bounds, defaults, provenance, coverage, nulls, error handling and related tests. [KPI registry](../business/kpi_registry.md) and [analytics interfaces](../architecture/ai_tool_contracts.md) define business semantics. Each example shows a native call, its normalized LangChain equivalent without transport IDs, and a response excerpt from [frozen synthetic results](../../configs/llm/analytics_expected.json). Examples are deterministic references, independent of model success.

## query_set_adoption

Measure set reach or copy mix. SetRequest supports penetration_rate (C2-002), usage_share (C2-001) and top5_concentration (ADOPT-02). Use single_entity, ranking or time_series. Requires the shared adoption fields. Returns proportion rows via dashboard_demo.load_snapshot and metrics.adoption._row.

> What was F07 set penetration from 2026-03-02 to 2026-03-09 exclusive?
>
> Quel est le taux de pénétration de F07 du 2026-03-02 au 2026-03-09 exclu ?

```json
{
  "native": {
    "function": {
      "name": "query_set_adoption",
      "arguments": {
        "set_code": "F07",
        "start": "2026-03-02",
        "end": "2026-03-09",
        "metric": "penetration_rate"
      }
    }
  },
  "langchain": {
    "name": "query_set_adoption",
    "args": {
      "set_code": "F07",
      "start": "2026-03-02",
      "end": "2026-03-09",
      "metric": "penetration_rate"
    },
    "type": "tool_call"
  },
  "excerpt": {
    "metric_id": "C2-002",
    "status": "available",
    "rows": [
      {
        "set_code": "F07",
        "start": "2026-03-02",
        "end_exclusive": "2026-03-09",
        "value": 0.6730769230769231,
        "status": "available",
        "numerator": 105,
        "denominator": 156
      }
    ]
  }
}
```

## query_card_adoption

Measure exact recorded printing use. CardRequest supports inclusion_rate (C1-001), total_copies (C1-002) and mean_copies_per_including_deck (C1-003). Same three adoption modes. Use collector_number only for single printing or series. Returns proportions, played copies or copies_per_deck via dashboard_demo.load_snapshot and metrics.adoption._row.

> How many copies of F07 printing 007 were played from 2026-03-02 to 2026-03-09 exclusive?
>
> Combien d’exemplaires de F07 numéro 007 ont été joués du 2026-03-02 au 2026-03-09 exclu ?

```json
{
  "native": {
    "function": {
      "name": "query_card_adoption",
      "arguments": {
        "set_code": "F07",
        "start": "2026-03-02",
        "end": "2026-03-09",
        "collector_number": "007",
        "metric": "total_copies"
      }
    }
  },
  "langchain": {
    "name": "query_card_adoption",
    "args": {
      "set_code": "F07",
      "start": "2026-03-02",
      "end": "2026-03-09",
      "collector_number": "007",
      "metric": "total_copies"
    },
    "type": "tool_call"
  },
  "excerpt": {
    "metric_id": "C1-002",
    "status": "available",
    "rows": [
      {
        "set_code": "F07",
        "start": "2026-03-02",
        "end_exclusive": "2026-03-09",
        "value": 48,
        "status": "available",
        "collector_number": "007",
        "numerator": 48
      }
    ]
  }
}
```

## explain_set_growth

Decompose usage_share (C2-001) changes without causal claims. GrowthRequest requires set_code, previous and current as ordered starts. Optional period defaults to week or use month. metrics.intelligence.explain_set_growth compares the full snapshot. Returns both shares, signed net change, up to five printing contributions and Other Cards residual in percentage points. Undefined comparisons retain nulls.

> Explain F07 usage share growth by printing from week 2026-02-23 to week 2026-03-02.
>
> Quelles cartes contribuent à la variation de la part de F07 entre les semaines du 2026-02-23 et du 2026-03-02 ?

```json
{
  "native": {
    "function": {
      "name": "explain_set_growth",
      "arguments": {
        "set_code": "F07",
        "previous": "2026-02-23",
        "current": "2026-03-02"
      }
    }
  },
  "langchain": {
    "name": "explain_set_growth",
    "args": {
      "set_code": "F07",
      "previous": "2026-02-23",
      "current": "2026-03-02"
    },
    "type": "tool_call"
  },
  "excerpt": {
    "metric_id": "C2-001",
    "status": "available",
    "rows": [
      {
        "set_code": "F07",
        "start": "2026-02-23",
        "end_exclusive": "2026-03-02",
        "value": 0.08247863247863248,
        "status": "available",
        "numerator": 772,
        "denominator": 9360
      },
      {
        "set_code": "F07",
        "start": "2026-03-02",
        "end_exclusive": "2026-03-09",
        "value": 0.050854700854700854,
        "status": "available",
        "numerator": 476,
        "denominator": 9360
      }
    ],
    "growth": {
      "change_pp": -3.1623931623931623,
      "contributors": [
        {
          "collector_number": "016",
          "contribution_pp": -0.5128205128205128
        },
        {
          "collector_number": "007",
          "contribution_pp": -0.42735042735042733
        },
        {
          "collector_number": "008",
          "contribution_pp": -0.42735042735042733
        },
        {
          "collector_number": "002",
          "contribution_pp": -0.38461538461538464
        },
        {
          "collector_number": "010",
          "contribution_pp": -0.38461538461538464
        }
      ],
      "other_pp": -1.0256410256410255
    }
  }
}
```

## get_set_forecast

Inspect a historical one-week estimate. ForecastRequest requires set_code, metric (penetration_rate or usage_share) and target_week Monday. No other inputs. ml.artifacts.forecast_set_adoption reads the verified selected output. ForecastDetails indicates baseline or experimental family, selection, final evaluation MAE in points, available rows, origin, stored target and uncertainty. Only the stored target is available. Insufficient evidence or an absent target yields null. No alternate-model prediction or live guarantee is inferred.

> What is the frozen F07 usage share forecast for target week 2026-04-06?
>
> Quelle est la prévision archivée de la part d’utilisation de F07 pour le 2026-04-06 ?

```json
{
  "native": {
    "function": {
      "name": "get_set_forecast",
      "arguments": {
        "set_code": "F07",
        "metric": "usage_share",
        "target_week": "2026-04-06"
      }
    }
  },
  "langchain": {
    "name": "get_set_forecast",
    "args": {
      "set_code": "F07",
      "metric": "usage_share",
      "target_week": "2026-04-06"
    },
    "type": "tool_call"
  },
  "excerpt": {
    "metric_id": "C2-001",
    "status": "available",
    "rows": [
      {
        "set_code": "F07",
        "start": "2026-04-06",
        "end_exclusive": "2026-04-13",
        "value": 0.057692307692307696,
        "status": "available"
      }
    ],
    "forecast": {
      "forecast_origin": "2026-04-06T00:00:00Z",
      "origin_week": "2026-03-30",
      "target_week": "2026-04-06",
      "method": "Last Value",
      "family": "baseline",
      "selected": true,
      "final_mae_pp": 0.9045584045584046,
      "evaluated_rows": 24,
      "uncertainty": "unquantified"
    }
  }
}
```

## get_set_anomalies

Review a historical alert. AnomalyRequest requires set_code, week Monday and any set metric. Optional method defaults to Median / MAD or choose Isolation Forest. ml.anomaly_artifacts.detect_set_anomalies returns set-week evidence. Assessment separates method status and score from the selected metric’s observed proportion, historical median, reference weeks and metric status. Classify as flagged, normal or unassessable. Scores have method-specific scales and cannot be interpreted as probabilities.

> Assess F07 anomalies for week 2026-03-02 using Median / MAD with penetration rate as context.
>
> Évaluez les anomalies de F07 pour la semaine du 2026-03-02 avec Median / MAD et le taux de pénétration.

```json
{
  "native": {
    "function": {
      "name": "get_set_anomalies",
      "arguments": {
        "set_code": "F07",
        "metric": "penetration_rate",
        "week": "2026-03-02"
      }
    }
  },
  "langchain": {
    "name": "get_set_anomalies",
    "args": {
      "set_code": "F07",
      "metric": "penetration_rate",
      "week": "2026-03-02"
    },
    "type": "tool_call"
  },
  "excerpt": {
    "metric_id": "C2-002",
    "status": "adoption anomaly",
    "rows": [
      {
        "set_code": "F07",
        "start": "2026-03-02",
        "end_exclusive": "2026-03-09",
        "value": 0.6730769230769231,
        "status": "adoption anomaly"
      }
    ],
    "anomaly": {
      "method": "Median / MAD",
      "score": 7.08215297450425,
      "median": 0.33653846153846156,
      "reference_weeks": [
        "2026-02-23",
        "2026-02-16",
        "2026-02-09",
        "2026-02-02",
        "2026-01-26",
        "2026-01-19"
      ],
      "metric_status": "adoption anomaly",
      "method_status": "adoption anomaly",
      "assessment": "flagged"
    }
  }
}
```

# Tool catalog

All entries are version 1.0, fictional-v1, read-only benchmark mocks. [Shared arguments, provenance, nulls, errors, access rules and tests](tool_contracts.md) apply to each. See the [KPI registry](../business/kpi_registry.md) and [analytical interfaces](../architecture/ai_tool_contracts.md) for authoritative definitions. Examples show a native function object followed by its deterministic result.

## query_set_adoption

How broadly does a set appear? Require set_code and metric. Use C2-002 for penetration among eligible decks or C2-001 for share of known-set copies. Both return percentages. Optional start, end and period follow the shared defaults. Related interface is metrics.adoption.query_adoption with AdoptionQuery.

> What is NOVA set penetration?
>
> Quel est le taux de pénétration de la série NOVA ?

```json
{"function":{"name":"query_set_adoption","arguments":{"set_code":"NOVA","metric":"C2-002"}}}
```

```json
{"source":"fictional-v1","set_code":"NOVA","metric":"C2-002","unit":"percent","rows":[{"start":"2026-01-12","collector_number":null,"numerator":50,"denominator":100,"value":50.0,"status":"available"}]}
```

## query_card_adoption

How frequently does a printing appear? Require set_code and metric. C1-001 measures inclusion as a percentage of eligible decks. C1-002 counts copies in decks. Alongside shared date options, optional collector_number is an exact string, default null. Omit it for rankings. Optional integer top ranges from 1 to 5 and defaults to 5 per period. Sort descending by value then ascending collector string. Related interface is metrics.adoption.query_adoption with AdoptionQuery.

> How many copies of NOVA 007 were played?
>
> Combien d’exemplaires de NOVA 007 ont été joués ?

```json
{"function":{"name":"query_card_adoption","arguments":{"set_code":"NOVA","metric":"C1-002","collector_number":"007"}}}
```

```json
{"source":"fictional-v1","set_code":"NOVA","metric":"C1-002","unit":"copies","rows":[{"start":"2026-01-12","collector_number":"007","numerator":100,"denominator":null,"value":100.0,"status":"available"}]}
```

## explain_set_growth

Which printings contributed to a change in C2-001? Require set_code, previous and current. No optional fields. Compare copy shares using all fixture printings and report signed percentage points. This accounting decomposition cannot establish causes. Related interface is metrics.intelligence.explain_set_growth with a complete snapshot and set_code mapped to code.

> Explain NOVA usage share growth between the weeks starting January 5 and 12, 2026.
>
> Quelles cartes expliquent la variation de la part de NOVA entre les semaines du 5 et du 12 janvier 2026 ?

```json
{"function":{"name":"explain_set_growth","arguments":{"set_code":"NOVA","previous":"2026-01-05","current":"2026-01-12"}}}
```

```json
{"source":"fictional-v1","set_code":"NOVA","status":"available","previous":"2026-01-05","current":"2026-01-12","denominators":[1000,1000],"change_pp":3.0,"contributions_pp":{"007":4.0,"012":-1.0},"residual_pp":0.0}
```

## Entity-aware V4

Dashboard Data Analysis uses V4. The single-question CLI accepts --schema V4. The five registered tools accept an exact expansion_name in place of set_code when verified. Only query_card_adoption supports card_name and selection. Fiction-2 uses codes for expansions. Example model arguments for query_card_adoption are `{"metric":"total_copies","window":"2026-03-02","card_name":"Fable F07 7"}`. The resulting V2 request retains F07 and 007, single_entity, total, start 2026-03-02 and exclusive end 2026-03-09 with default top 5.
