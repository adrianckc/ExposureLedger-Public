def describe(c, r, tr, stamp):
    counts = r["counts"]
    labels = tr(
        {
            "confirmed": "Confirmed",
            "potential": "Potential",
            "blocked": "Blocked",
            "unknown": "Unknown",
            "local": "Local",
            "outside": "Outside",
        },
        {
            "confirmed": "已證實",
            "potential": "可能",
            "blocked": "已阻擋",
            "unknown": "未明",
            "local": "內部處理",
            "outside": "範圍外",
        },
    )
    actions = tr(
        {"forward": "Forward", "redirect": "Redirect", "delete": "Delete", "move": "Move"},
        {"forward": "轉寄", "redirect": "重新導向", "delete": "刪除", "move": "移動"},
    )
    n = r["received"]
    active = r["active"]
    matched = r["matched"]
    lost = len(r["unmatched"])
    trace_status = (
        f"The review could not link {lost} trace row{'s' if lost != 1 else ''}."
        if lost
        else "No trace rows remain unlinked."
    )
    complete = r["history_complete"]
    return dict(
        title=tr("Mailbox exposure review", "郵箱外傳風險覆核"),
        status=tr("External delivery evidence found", "找到向外送遞的證據")
        if counts["confirmed"]
        else tr("No confirmed delivery in this scope", "此範圍內未能證實向外送遞"),
        summary=tr(
            f"The review covers {n} message{'s' if n != 1 else ''}. "
            f"Of these, {active} arrived while a rule was active and {matched} met an external rule’s conditions. "
            f"{trace_status}",
            f"檢視範圍內共 {n} 封郵件，當中 {active} 封於規則生效期間收到，{matched} 封符合外部轉寄條件。尚有 {lost} 筆追蹤紀錄未能配對。",
        ),
        metrics=[(labels[k], counts[k]) for k in ("confirmed", "potential", "blocked", "unknown")],
        checks={
            "HISTORY": tr(
                "Confirm the supplied timeline against mailbox audit records.",
                "對照郵箱稽核紀錄核實規則生效時間。",
            )
            if complete
            else tr(
                "Recover missing rule history before narrowing the scope.",
                "先補回缺失的規則歷程，才收窄範圍。",
            ),
            "TRACE": tr(
                "Reconcile missing fields, conflicting results and trace coverage.",
                "核對缺失欄位、互相矛盾的結果及追蹤覆蓋範圍。",
            ),
            "DELIVERY": tr(
                "Verify the action, external destination and delivery reference for each route.",
                "逐條核實動作、外部目的地及送遞證據。",
            ),
        },
        limit=tr(
            "A matching condition alone does not prove delivery. Delivery records cannot establish that a recipient opened a message. One message may match multiple revisions and counts once.",
            "符合條件並不足以證明送遞，送遞紀錄亦不能證明收件人已閱讀。每封郵件只計一次，即使同時符合多條規則。",
        ),
        tables=[
            (
                tr("Rule intervals", "規則生效時段"),
                tr(
                    ["Version", "Action", "Start", "End", "Candidates"],
                    ["版本", "動作", "開始", "結束", "候選"],
                ),
                [
                    (
                        "V" + str(i + 1),
                        actions[x["action"]],
                        stamp(x["start"]),
                        stamp(x["end"]),
                        x["candidates"],
                    )
                    for i, x in enumerate(r["windows"])
                ],
            ),
            (
                tr("Message ledger", "逐封郵件核對"),
                tr(
                    ["Message", "Received", "Routes", "Trace rows", "Unlinked", "Result"],
                    ["郵件", "收到時間", "路徑", "追蹤紀錄", "未配對", "結果"],
                ),
                [
                    (
                        "M" + str(i + 1),
                        stamp(e["time"]),
                        len(e["routes"]),
                        sum(len(a["traces"]) for a in e["routes"]),
                        len(e["unmatched"]),
                        labels[e["outcome"]],
                    )
                    for i, e in enumerate(r["ledger"])
                ],
            ),
        ],
    )
