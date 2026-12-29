# ExposureLedger · v1.0.1

[繁體中文](README.zh-HK.md) · [Technical guide](docs/TECHNICAL.md) · [All eight tools](https://github.com/adrianckc/SOC-Investigation-Portfolio) · [License](LICENSE)

**ExposureLedger traces emails to confirm which ones reached an external address.**<br>
追查哪些電郵已送達外部地址。

**Offline simulation · 離線模擬**　IBM QRadar · Microsoft Sentinel · Splunk · Elastic<br>
Synthetic exports only. No live SIEM connection or model is required.

## Which messages actually reached an external address?

Run `docker compose up --build --wait --wait-timeout 120` in this checkout. Open [ExposureLedger](http://127.0.0.1:8768) and select **01 Finance mailbox**. For the eight-tool dashboard, launch [ClosureLens](https://github.com/adrianckc/ClosureLens-Public) and open `/workflow`. It can also run this analysis on its own.

Select rule revision V1. Message M02 arrived when forwarding was enabled at 09:42 UTC. Trace T01 confirms delivery. Compare M12 at the 14:18 disable boundary, then open Conflicting traces to see why M02 becomes uncertain.

**Expected result**

Two confirmed, two potential, two blocked and two unknown. The remaining four messages have an internal action or fall outside the external conditions. A matching rule alone cannot prove delivery.

[Run the tests and check both report languages](docs/TECHNICAL.md#verification) · [View the example](examples/01%20Finance%20mailbox.json)

By [Adrian Choy (@adrianckc)](https://github.com/adrianckc) · [PolyForm Noncommercial 1.0.0](LICENSE) · [Required notice](NOTICE) · [Third-party terms](THIRD_PARTY_NOTICES.md)<br>
For commercial use, contact the author separately. 商業用途請先與作者另議。

---

Which messages have evidence of an external delivery? Replay mailbox-rule revisions and check each candidate against scoped transport evidence.

## Eight-tool SOC workflow

**Optional event-driven lab:** [SOC Event Gateway v1.0.0](https://github.com/adrianckc/ClosureLens-Public/blob/soc-events-v1.0.0/soc_events/README.md) accepts signed, fixed synthetic events for the pinned standalone ExposureLedger engine via a shared local-only HTTP gateway, with persistent deduplication, bounded queue/retries and human review. It is a separate optional capability, not a live integration or operational approval; existing app/CLI/MCP behavior remains unchanged.

**Optional AI-agent integration:** [SOC MCP Hub v1.0.0 setup](https://github.com/adrianckc/ClosureLens-Public/blob/soc-mcp-v1.0.0/soc_mcp/README.md) provides eight read-only tools for pinned standalone ExposureLedger, BlockImpact, SightImpact and QueueTwin synthetic demonstrations via local stdio. This separate capability does not change the application, connect to live systems or authorize operational actions.

Use the exact review mailbox and a time window that overlaps the investigation. Follow matching trace IDs, times and forwarding actions into independent ClosureLens receipts. Unresolved delivery questions require a ShiftTrace follow-up and proof before approval.

Open **SOC workflow · Export this stage**. Check the parent investigation ID, tenant and subject. Confirm and download the stage. In [ClosureLens](https://github.com/adrianckc/ClosureLens-Public/blob/main/EIGHT_TOOLS.md), open [Analyses → Link files](http://127.0.0.1:8766/workflow), preview and apply. **Reports → Analysis files → Case** returns a native input you can reopen here. English and Hong Kong Traditional Chinese reports work with AI off.

**香港繁體中文**　請使用與覆核相同的郵箱及有重疊的時段。核對追蹤編號、時間和轉寄動作後，可直接查看 ClosureLens 獨立證據。送達疑點須先交更及提交證明，才可批准結案。 在「SOC 調查流程 · 匯出此階段」核對主個案編號、租戶和調查對象，再到統一總覽的「專項分析 → 連結檔案」預覽。原始 JSON 含未遮蔽資料，請妥善保管。

`POST /workflow/stage` accepts the original case as the JSON string `document` with `tenant`, `subject`, `investigation_id` and `confirmed: true`. The `soc-study/v1` packet preserves the native case ID. Verify the scope and origin independently. This unmasked file contains a checksum without a signature.

[English PDF](samples/ExposureLedger-en.pdf) · [繁體中文 PDF](samples/ExposureLedger-zh-HK.pdf) · [English HTML](samples/ExposureLedger-en.html) · [繁體中文 HTML](samples/ExposureLedger-zh-HK.html) · [Mobile](samples/mobile.png)

![Interactive exercise](preview.png)

## Run the example

Use Python 3.12+ on a trusted workstation. The React build and synthetic cases are included. Local AI is optional and disabled by default. No vendor connection or account is needed.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

Open [the local workspace](http://127.0.0.1:8768). On Windows use **Start.cmd** after setup. On Linux and macOS use `.venv/bin/python`. Keep the service on loopback. Save edited cases before changing examples.

## Read the finance example

Select **V1** and inspect **M02**. It arrived when the rule was enabled at 09:42 UTC. T01 links to an external delivery. At 11:20 the action changes to redirect. M06 belongs to this new revision. M12 arrives at the 14:18 disable boundary and falls outside the rule.

| Messages | What the example establishes |
|---|---|
| 12 received | 10 arrived while at least one rule was active. |
| 7 complete external matches | 2 delivered, 2 potential, 2 explicitly blocked, 1 missing trace coverage. |
| 1 incomplete condition | M11 lacks a subject. It joins M07 in the two unknowns. |
| 4 remaining | 1 internal action and 3 outside the conditions or intervals. |

Switch to **Conflicting traces**. A second transport result conflicts with T01, so M02 moves to unknown. M05 has a trace for a different destination. It is flagged for reconciliation.

在「財務郵箱」中選擇「未明」。M07 的追蹤紀錄有時段缺口，M11 缺少主旨，處理方法不同。另選「追蹤紀錄矛盾」，核對重複紀錄與矛盾紀錄如何影響管理層數字。

## Evidence contract

Use a single scoped mailbox and a reviewed list of internal domains. This exercise uses exact, case-insensitive address and domain comparisons. Supply normalized addresses and include each internal subdomain explicitly. Keep aliases separate unless ownership is independently verified. The clock for the rule match is the received time.

1. **changes** uses a unique revision ID and the stable rule ID. Supply enable, modify and disable events. Every enable or modify is a full snapshot. Seed rules that were already active before the review. The simulator clips half-open intervals to `[start,end)`. Ambiguous changes for the same rule at one time are rejected.
2. **messages** uses a stable scoped ID, arrival time, mailbox and optional subject, sender and header recipient. The conditions for exact sender domain, recipient and any case-insensitive subject substring combine with AND. A missing field that could change the result stays uncertain. There is no mail-server emulation, exception evaluation, hidden-rule discovery or priority handling.
3. **traces** needs a distinct trace ID, message ID, rule, revision, destination, action, result and time. Correlate these fields from verified exports first. An exact association uses `[received,received + delay_minutes)` through `as_of`. A trace can follow the end of the rule. Keep an independent evidence trail for any enrichment. The import never contacts a mailbox.
4. `trace_coverage` contains analyst-verified complete intervals. Gaps without decisive evidence force uncertainty. Incomplete rule history makes every unconfirmed in-scope message unknown. Missing source messages cannot be counted. The totals describe supplied rows only.

For a route, a positive delivery or explicit block must have corresponding trace evidence. Contradictory outcomes on that route remain unknown. A deferred trace or rule-only match with full coverage remains potential. At message level, one confirmed external route establishes a delivery even when another route is unresolved. Otherwise unlinked traces, incomplete history and uncertain external routes require review, followed by potential, blocked, local and outside. An uncertain internal move cannot erase a verified external block. Identical copies of an ID count once, conflicting copies fail validation.

A delivery record cannot establish readership. Review the [Exchange Online message trace documentation](https://learn.microsoft.com/en-us/exchange/monitoring/trace-an-email-message/message-trace-modern-eac) for the vendor data source. The categories and joins here are explicit lab conventions.

## Version 1.0.1: indexed Python ledger

The offline Python engine now sweeps ordered rule boundaries and merges overlapping or adjacent trace-coverage spans. It preserves the original half-open interval, evidence, ordering and safety-cap semantics; only the release string changes in the analysis output. No Rust library, compiler, or new runtime dependency is needed. The [experimental comparison](https://github.com/adrianckc/ExposureLedger-Public/releases/tag/experiment-20261229-indexed-ledger) measured approximately 1.88× speedup in a sparse synthetic workload and 1.23× in a dense nonmatching workload on Windows; the trace-heavy 30,000-route workload was essentially unchanged. These are experiment-specific medians, not a universal performance guarantee.

For rollback, use the previous source commit `79de9fcef113ed01739f1c53c2a910a9b9a39c5f` in a separate checkout and rebuild using its existing instructions. The case and report schemas retain version 1.

## Reproduce and review

```sh
python app.py "examples/01 Finance mailbox.json"
python -m unittest -v
```

The CLI examples use the environment with dependencies installed. See the [runbook](RUNBOOK.md) for all twelve SIEM presets, custom mappings, the API, masked reports, optional PDF setup, Ollama or another loopback model, and browser checks. Raw JSON and imported cases may contain sensitive values. Keep them outside Git. Reports use scoped aliases and omit user-entered text. Review times, counts and assumptions before sharing.

The tests exercise synthetic exports, including QRadar, Sentinel and Splunk, through import and re-analysis. Confirm field semantics, export completeness and scope independently. This is a single-user local lab.
