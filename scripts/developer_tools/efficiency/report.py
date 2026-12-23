"""Human-readable view of the aggregate statistics."""


def render(data):
    lines = ["# Remis 翻译效率基准", "",
             f"本次读取 {len(data['tasks'])} 个任务，跳过 {len(data['skipped'])} 个。"
             "请求按任务内 ID 合并。失败任务单列，缺少用量的请求不补估。",
             "", "|状态|任务|请求|有用量|输入|输出|模型写入行|归档沿用行|源文回退|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for status, group in [*data["by_status"].items(), ("全部", data["all"])]:
        t, o = group["totals"], group["origins"]
        lines.append(f"|{status}|{group['tasks']}|{t['requests']}|{t['receipts']}|"
                     f"{t['input_tokens']:,}|{t['output_tokens']:,}|{o['model']:,}|"
                     f"{o['archive']:,}|{o['source_fallback']}|")
    group = data["by_status"].get("completed")
    if group:
        lines += ["", "## 完成任务", "", "|阶段|请求|输入|输出|因长度停止|",
                  "|---|---:|---:|---:|---:|"]
        for name, label in (("first", "正文首轮"), ("retry", "正文额外尝试"),
                            ("unbatched", "无批次标识（含元数据、内嵌修复）"), ("unknown", "未知")):
            s = group["stages"][name]
            lines.append(f"|{label}|{s['requests']}|{s['input_tokens']:,}|{s['output_tokens']:,}|"
                         f"{s['length_stops']}|")
        for kind, label in (("single", "单条翻译"), ("recovery", "内嵌修复相关"), ("unclassified", "未分类")):
            items = [t["unbatched"][kind] for t in data["tasks"]
                     if t["status"] == "completed" and kind in t["unbatched"]]
            if items:
                lines += ["", f"无批次标识中，{label} {sum(x['requests'] for x in items)} 次，"
                          f"合计输入 {sum(x['input_tokens'] for x in items):,} tokens。"]
        total = group["totals"]
        if total["cached_input_tokens_samples"] and total["reasoning_tokens_samples"]:
            lines += ["", f"回执报告缓存输入 {total['cached_input_tokens']:,}、推理 "
                      f"{total['reasoning_tokens']:,} tokens，均不再累加。"]
        if total["cached_input_tokens_samples"] == total["requests"] and total["requests"]:
            lines.append(f"首轮缓存输入 {group['stages']['first']['cached_input_tokens']:,}，"
                         f"重试缓存输入 {group['stages']['retry']['cached_input_tokens']:,}。")
        rates = group["per_1000_model_rows"]
        if rates:
            lines += ["", f"按 {group['normalized_tasks']} 个证据齐全的完成任务、"
                      f"{group['normalized_rows']:,} 条模型写入行归一化，每千行消耗 "
                      f"{rates['input_tokens']:,.1f} 输入、{rates['output_tokens']:,.1f} 输出，"
                      f"共 {rates['requests']:.2f} 次请求。含重试和无批次请求。"
                      "写入不代表人工验收，多语言任务分别计入。"]
            if "task_seconds" in rates:
                lines.append(f"各任务墙钟时间之和折算每千行 {rates['task_seconds']:.1f} 秒。")
        if group["prompts"]:
            p = group["prompts"]
            lines += ["", "## 完成任务首轮提示分解", "",
                      f"使用 {data['tokenizer']} 离线计数，识别编号列表 "
                      f"{p['parsed_batches']}/{group['stages']['first']['requests']} 批。"
                      "分段编码会有边界误差，消息正文不含服务端封装。",
                      "", "|区块|估算 tokens|", "|---|---:|"]
            for k, label in (("source", "待译列表"), ("glossary", "术语"), ("command", "命令参考"),
                             ("reminder", "末尾提醒"), ("other", "其他消息内容")):
                lines.append(f"|{label}|{p[k + '_tokens']:,}|")
            lines += ["", f"可见消息合计 {p['body_tokens']:,} tokens。"
                      f"术语候选 {p['glossary_terms']:,} 条，旧格式显式标注的模糊候选 {p['fuzzy_terms']:,} 条，"
                      f"其中显示置信度 0.3–0.5 的有 {p['weak_fuzzy_terms']:,} 条。"
                      f"批内重复源文 {p['duplicate_rows']:,} 行。两项都需结合语境判断可否省略。"]
            if p.get("sense_terms"):
                lines += ["", f"新版候选 {p['sense_terms']:,} 条，其中仅供参考 {p['suggestion_terms']:,} 条。"
                          "新版未显示匹配方式和置信度，不能据此比较新旧模糊命中数。"]
            if p["checked_fuzzy_terms"]:
                lines += ["", f"对 {p['checked_fuzzy_terms']:,} 条可检查的 ASCII 模糊候选，"
                          f"排除常见英语停用词后，{p['unanchored_fuzzy_terms']:,} 条没有任何完整单词"
                          "出现在同批原文中。此指标用于筛查，也会命中正确的词形变化。"]
    lines += ["", "## 任务明细", "", "耗时为任务墙钟秒数。P95 取正文请求（含重试）的提供方调用计时，单位为秒。"
              "语料列为源文集合指纹前缀，相同文本的不同语言任务不可当成独立项目。",
              "", "|任务|状态|语言|语料|首轮|重试|输入|输出|耗时|P95|证据缺口|",
              "|---|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for task in data["tasks"]:
        t, s = task["totals"], task["stages"]
        lines.append(f"|{task['id'][:8]}|{task['status']}|{' '.join(task['languages'])}|"
                     f"{(task['corpus_sha256'] or '-')[:8]}|{s['first']['requests']}|"
                     f"{s['retry']['requests']}|{t['input_tokens']:,}|{t['output_tokens']:,}|"
                     f"{task['seconds']}|{task['latency_p95_s']}|{dict(task['issues']) or '无'}|")
    for task in data["tasks"]:
        if task["rows"]["result_write_gap"]:
            lines.append("")
            lines.append(f"{task['id'][:8]} 的批结果行数与模型写入及源文回退行数相差 "
                         f"{task['rows']['result_write_gap']} 行。")
    for job, r in data["repairs"].items():
        lines += ["", f"## 独立修复任务 {job[:8]}", "",
                  f"{r['issues']} 条问题对应 {r['unique_targets']} 个文件与键组合。"
                  f"{r['batches']} 个子批共 {r['attempts']} 次修订尝试，生成 {r['reflections']} 次反思，"
                  f"耗时 {r['seconds']:.1f} 秒。问题状态为 {r['issue_statuses']}。"
                  "这些是工作流记录，未计入翻译请求与 token。"]
    lines += ["", "原记录未单独计时的术语检索、序列化、落盘和归档阶段不估算耗时。"
              "本报告仅覆盖指定目录仍保留的任务。", ""]
    return "\n".join(lines)
