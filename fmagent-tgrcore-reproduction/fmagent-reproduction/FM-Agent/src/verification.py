from config import (
    MAX_WORKERS,
    LLM_MODEL,
    LLM_OPENCODE_MODEL,
    LLM_PROVIDER,
    VALIDATOR_TIMEOUT_SECONDS,
)
from .parser import parse_input_function
from .reasoner import reasoner, _parse_spec_conditions, _sanitize_strings
from .file_utils import is_file_ready
from .stage1 import (
    VALIDATED_STATUSES,
    class_default_status,
    classify_function,
    detect_high_risk_families,
    extracted_relpath,
    normalize_bug_kind,
    normalize_evidence_type,
    normalize_status,
    result_id_from_relpath,
    should_run_active_validator,
    summarize_records,
)
import os
import re
import json
import time
import logging
import subprocess


EXT_TO_LANG = {
    ".rs": "Rust", ".c": "C", ".h": "C",
    ".cpp": "C++", ".cc": "C++", ".cxx": "C++", ".hpp": "C++",
    ".py": "Python", ".cu": "CUDA",
    ".java": "Java", ".go": "Go",
    ".cs": "C#",
    ".kt": "Kotlin", ".kts": "Kotlin",
    ".swift": "Swift",
    ".php": "PHP",
    ".rb": "Ruby",
    ".scala": "Scala", ".sc": "Scala",
    ".dart": "Dart",
    ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript", ".tsx": "TypeScript",
    ".ets": "ArkTS",
    ".cuh": "CUDA",
}


def streaming_reasoner(input_dir, output_dir, file_list=None, proj_dir=None, work_dir=None, poll_interval=2, spec_proc=None, spec_procs=None, already_processed=None):
    """Continuously watch input_dir for ready files, verify them, and validate bugs."""
    if work_dir is None:
        work_dir = proj_dir
    os.makedirs(output_dir, exist_ok=True)
    processed = set(already_processed) if already_processed else set()

    # Build the set of expected files from file_list (only code files)
    if file_list is not None:
        expected_files = set(
            os.path.join(input_dir, rel) for rel in file_list
            if os.path.splitext(rel)[1] in EXT_TO_LANG
        )
    else:
        expected_files = None

    import concurrent.futures

    # Count source files to reason about
    if expected_files is not None:
        num_functions = sum(
            1 for f in expected_files
            if os.path.splitext(f)[1] in EXT_TO_LANG
        )
    else:
        num_functions = sum(
            1 for root, _, files in os.walk(input_dir)
            for fname in files
            if os.path.splitext(fname)[1] in EXT_TO_LANG
        )
    print(f"Functions to reason about: {num_functions}")

    logging.info(f"Watching {input_dir} for ready files (poll every {poll_interval}s)...")
    completed_count = 0

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            reasoning_futures = {}
            validation_futures = {}

            while True:
                # Scan for new ready files
                for root, _, files in os.walk(input_dir):
                    for fname in files:
                        ext = os.path.splitext(fname)[1]
                        if ext not in EXT_TO_LANG:
                            continue
                        file_path = os.path.join(root, fname)
                        if expected_files is not None and file_path not in expected_files:
                            continue
                        if file_path in processed:
                            continue
                        if not is_file_ready(file_path):
                            continue

                        # File is ready and not yet processed
                        processed.add(file_path)
                        language = EXT_TO_LANG.get(ext, "C")
                        future = executor.submit(
                            _verify_single_file, file_path, input_dir, output_dir, language
                        )
                        reasoning_futures[future] = file_path
                        logging.info(f"Submitted: {file_path}")

                # Collect completed reasoning futures (non-blocking)
                done = [f for f in reasoning_futures if f.done()]
                for future in done:
                    fpath = reasoning_futures.pop(future)
                    try:
                        _, verdict = future.result()
                        completed_count += 1
                        rel_path = os.path.relpath(fpath, proj_dir) if proj_dir else os.path.relpath(fpath, input_dir)
                        # Submit bug validation for MISMATCH results; defer printing
                        if verdict == "MISMATCH" and proj_dir is not None:
                            rel = os.path.relpath(fpath, input_dir)
                            result_json_rel = os.path.join(
                                os.path.relpath(output_dir, proj_dir),
                                os.path.splitext(rel)[0] + ".json",
                            )
                            vf = executor.submit(
                                _validate_single_bug, result_json_rel, proj_dir, work_dir
                            )
                            validation_futures[vf] = (fpath, rel_path, result_json_rel, completed_count)
                            logging.info(f"Submitted validation: {fpath}")
                        else:
                            if verdict == "MATCH" or verdict == "SKIPPED":
                                label = "\033[32m✔\033[0m"
                                if verdict == "SKIPPED":
                                    label += " (no spec)"
                            else:
                                label = verdict
                            print(f"[{completed_count}/{num_functions}] {rel_path}: {label}")
                    except Exception as exc:
                        logging.error(f"Error verifying {fpath}: {exc}")

                # Collect completed validation futures (non-blocking)
                val_done = [f for f in validation_futures if f.done()]
                for future in val_done:
                    fpath, rel_path, result_json_rel, count = validation_futures.pop(future)
                    try:
                        future.result()
                        # Read validation result to check confirmation
                        parts = result_json_rel
                        prefix = os.path.join("fm_agent", "logic_verification_results") + os.sep
                        if parts.startswith(prefix):
                            parts = parts[len(prefix):]
                        elif parts.startswith("fm_agent/logic_verification_results/"):
                            parts = parts[len("fm_agent/logic_verification_results/"):]
                        bug_id = os.path.splitext(parts)[0].replace(os.sep, "--").replace("/", "--")
                        result_path = os.path.join(work_dir, "bug_validation", f"{bug_id}.result.json")
                        confirmed = False
                        if os.path.exists(result_path):
                            with open(result_path) as rf:
                                result_data = json.load(rf)
                            confirmed = normalize_status(result_data.get("confirmation_status")) in VALIDATED_STATUSES
                        if confirmed:
                            print(f"[{count}/{num_functions}] {rel_path}: \033[31m✘\033[0m")
                        else:
                            print(f"[{count}/{num_functions}] {rel_path}: \033[32m✔\033[0m")
                        logging.info(f"Validation completed: {fpath} (confirmed={confirmed})")
                    except Exception as exc:
                        logging.error(f"Validation error for {fpath}: {exc}")

                # Check if all expected files have been processed
                all_reasoning_done = (
                    expected_files is not None
                    and processed >= expected_files
                    and not reasoning_futures
                )
                if all_reasoning_done and not validation_futures:
                    logging.info("All files verified and validated. Done.")
                    break

                # Detect if spec generation subprocess(es) exited before all files are ready
                # Support both single spec_proc and multiple spec_procs
                _all_procs = spec_procs if spec_procs else ([spec_proc] if spec_proc else None)
                if _all_procs is not None and all(p.poll() is not None for p in _all_procs):
                    unready = (expected_files or set()) - processed
                    if unready and not reasoning_futures and not validation_futures:
                        exit_codes = [p.returncode for p in _all_procs]
                        if not processed:
                            # No function got a spec at all – this is an error
                            logging.warning(
                                f"Spec generation process(es) exited (codes {exit_codes}) "
                                f"but no files received [SPEC]/[INFO] markers."
                            )
                        else:
                            # Some functions are missing specs – treat them as correct
                            logging.warning(
                                f"Spec generation process(es) exited (codes {exit_codes}), "
                                f"{len(unready)} files missing specs, treating them as correct."
                            )
                            for uf in sorted(unready):
                                completed_count += 1
                                rel_path = os.path.relpath(uf, proj_dir) if proj_dir else os.path.relpath(uf, input_dir)
                                print(f"[{completed_count}/{num_functions}] {rel_path}: \033[32m✔\033[0m (no spec)")
                        break

                time.sleep(poll_interval)

    except KeyboardInterrupt:
        logging.info("Stopping watcher...")
        # Wait for in-flight tasks
        all_futures = {}
        all_futures.update(reasoning_futures)
        all_futures.update(validation_futures)
        for future in all_futures:
            fpath = all_futures[future]
            try:
                future.result()
                logging.info(f"Completed: {fpath}")
            except Exception as exc:
                logging.error(f"Error for {fpath}: {exc}")
        logging.info("Done.")

    # Generate validation summary after all work is done
    if proj_dir is not None:
        _generate_validation_summary(work_dir)

    return processed


def _verify_single_file(file_path, input_dir, output_dir, language):
    """Verify a single file and write the result JSON."""
    # Skip if already verified
    rel = os.path.relpath(file_path, input_dir)
    output_path = os.path.join(output_dir, os.path.splitext(rel)[0] + ".json")
    if os.path.exists(output_path):
        try:
            with open(output_path) as f:
                existing = json.load(f)
            verdict = existing.get("verdict", "ERROR")
            logging.info(f"Already verified, skipping: {file_path} (verdict={verdict})")
            return file_path, verdict
        except (json.JSONDecodeError, OSError):
            pass  # re-verify if existing result is corrupted

    try:
        with open(file_path, "r", errors="replace") as f:
            raw_content = f.read()
    except OSError:
        raw_content = ""
    function_class = classify_function(file_path, raw_content)

    func, spec, knowledge = parse_input_function(file_path)
    if not spec:
        return file_path, "SKIPPED"

    _, spec_post = _parse_spec_conditions(spec)
    result = reasoner(func, spec, knowledge, language)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if "passes the verification" in result:
        output = {"function": file_path, "function_class": function_class, "verdict": "MATCH", "gaps": None}
    elif result.startswith("Failed to "):
        output = {
            "function": file_path,
            "function_class": function_class,
            "verdict": "ERROR",
            "gaps": None,
            "error": result,
        }
    else:
        stmts = post_cond = reason_text = ""
        stmts_match = re.search(
            r"Statements triggering the violation:\n(.*?)\n\nPost-condition:", result, re.DOTALL
        )
        post_match = re.search(
            r"Post-condition:\n(.*?)\n\nReason for violation:", result, re.DOTALL
        )
        reason_match = re.search(r"Reason for violation:\n(.*)", result, re.DOTALL)

        if stmts_match:
            stmts = stmts_match.group(1).strip()
        if post_match:
            post_cond = post_match.group(1).strip()
        if reason_match:
            reason_text = reason_match.group(1).strip()

        output = {
            "function": file_path,
            "function_class": function_class,
            "verdict": "MISMATCH",
            "gaps": {
                "spec_claim": spec_post or "",
                "actual_behavior": post_cond,
                "code_evidence": stmts,
                "trigger_condition": reason_text,
            },
        }

    output = _sanitize_strings(output)
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    return file_path, output["verdict"]


def _validate_single_bug(result_json_rel, proj_dir, work_dir=None):
    """Validate one MISMATCH result with Stage 1 class-aware gating."""
    if work_dir is None:
        work_dir = proj_dir
    script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bug_id = result_id_from_relpath(result_json_rel)
    validation_dir = os.path.join(work_dir, "bug_validation")
    os.makedirs(validation_dir, exist_ok=True)

    result_json_path = os.path.join(proj_dir, result_json_rel)
    logic_result = _read_logic_result(result_json_path)
    source_file = logic_result.get("function", "")
    gaps = logic_result.get("gaps") or {}
    function_class = logic_result.get("function_class") or classify_function(source_file)
    trigger_summary = _summarize_trigger(gaps)
    salvage_context = _build_salvage_context(
        bug_id=bug_id,
        logic_result=logic_result,
        function_class=function_class,
    )

    if not should_run_active_validator(function_class):
        status, probe_type = class_default_status(function_class)
        _write_minimal_validation_files(
            validation_dir=validation_dir,
            bug_id=bug_id,
            logic_result=logic_result,
            function_class=function_class,
            status=status,
            probe_type=probe_type,
            command="",
            exit_code=None,
            duration_seconds=0.0,
            trigger_summary=trigger_summary,
        )
        return

    base_md_path = os.path.join(script_dir, "md", "bug_validator.md")
    with open(base_md_path, "r") as f:
        base_content = f.read()

    prompt_content = (
        "# Bug Validator\n\n"
        f"**Target result file:** `{result_json_rel}`\n"
        f"**Bug ID:** `{bug_id}`\n"
        f"**Function class:** `{function_class}`\n"
        f"**Required provider metadata:** provider=`{LLM_PROVIDER}`, model=`{LLM_MODEL}`\n\n"
        + salvage_context
        + "\n\n"
        "---\n\n"
        + base_content
    )

    prompt_filename = os.path.join("fm_agent", f"bug_validator_{bug_id}.md")
    prompt_path = os.path.join(proj_dir, prompt_filename)

    tmp_path = prompt_path + ".tmp"
    with open(tmp_path, "w") as f:
        f.write(prompt_content)
    os.replace(tmp_path, prompt_path)

    command = (
        f"opencode run --model {LLM_OPENCODE_MODEL} --file {prompt_filename} -- "
        "Follow the instructions in the attached file"
    )
    result_path = os.path.join(validation_dir, f"{bug_id}.result.json")
    log_path = os.path.join(work_dir, "fm_agent.log")
    start = time.time()
    exit_code = None
    timed_out = False
    try:
        with open(log_path, "a") as log_file:
            completed = subprocess.run(
                ["opencode", "run", "--model", LLM_OPENCODE_MODEL,
                 "--file", prompt_filename,
                 "--", "Follow the instructions in the attached file"],
                cwd=proj_dir,
                check=False,
                timeout=VALIDATOR_TIMEOUT_SECONDS,
                stdout=log_file,
                stderr=log_file,
            )
            exit_code = completed.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        exit_code = 124
    finally:
        try:
            os.remove(prompt_path)
        except OSError:
            pass

    duration = time.time() - start
    if timed_out:
        _write_minimal_validation_files(
            validation_dir=validation_dir,
            bug_id=bug_id,
            logic_result=logic_result,
            function_class=function_class,
            status="inconclusive",
            probe_type="none",
            command=command,
            exit_code=exit_code,
            duration_seconds=duration,
            trigger_summary=trigger_summary or "Validator timed out before producing a result.",
        )
        return

    if os.path.exists(result_path):
        _normalize_validation_result_file(
            result_path=result_path,
            logic_result=logic_result,
            function_class=function_class,
            command=command,
            exit_code=exit_code,
            duration_seconds=duration,
            trigger_summary=trigger_summary,
        )
        return

    _write_minimal_validation_files(
        validation_dir=validation_dir,
        bug_id=bug_id,
        logic_result=logic_result,
        function_class=function_class,
        status="error",
        probe_type="none",
        command=command,
        exit_code=exit_code,
        duration_seconds=duration,
        trigger_summary=trigger_summary or "Validator exited without writing a result JSON.",
    )


def _read_logic_result(path):
    try:
        with open(path, "r") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        logging.warning(f"Could not read logic result {path}: {exc}")
        return {"function": "", "gaps": {}, "function_class": "internal_helper"}


def _summarize_trigger(gaps):
    for key in ("trigger_condition", "actual_behavior", "spec_claim"):
        text = str((gaps or {}).get(key, "")).strip()
        if text:
            return re.sub(r"\s+", " ", text)[:500]
    return ""


def _build_salvage_context(bug_id, logic_result, function_class):
    """Build a Stage1_v3 false-negative guard section for the validator."""
    source_file = logic_result.get("function", "")
    gaps = logic_result.get("gaps") or {}
    gap_text = "\n".join(str(gaps.get(key, "")) for key in sorted(gaps))
    source_text = ""
    try:
        with open(source_file, "r", errors="replace") as f:
            source_text = f.read()
    except OSError:
        source_text = ""

    families = detect_high_risk_families(
        identifier=f"{bug_id}\n{source_file}",
        text=f"{gap_text}\n{source_text[:12000]}",
        function_class=function_class,
    )
    if not families:
        return (
            "## Stage1_v3 Review Mode\n\n"
            "- review_mode: `standard`\n"
            "- high_risk_families: `[]`\n"
        )

    source_signals = _source_salvage_signals(source_text)
    signal_text = "\n".join(f"- {signal}" for signal in source_signals[:12]) or "- none"
    return (
        "## Stage1_v3 Review Mode\n\n"
        "- review_mode: `high_risk_salvage`\n"
        f"- high_risk_families: `{families}`\n\n"
        "Before returning `not_confirmed`, do one focused salvage pass for these "
        "families. If the original mismatch reason is wrong but this same "
        "function contains a clear reachable bug in one of these families, "
        "confirm the corrected bug instead of discarding the whole report. "
        "Do not invent unrelated issues; require a public syscall/API, checker, "
        "chapter test, or normal build-tooling trigger.\n\n"
        "Source scan signals:\n"
        f"{signal_text}\n"
    )


def _source_salvage_signals(source_text):
    signals = []
    checks = [
        ("unchecked table/list index", r"(fd_table|semaphore_list|mutex_list|condvar_list)\s*\["),
        ("OpenFlags unwrap", r"OpenFlags::from_bits\([^)]*\)\.unwrap\(\)"),
        ("start-only pointer translation plus raw slice", r"translate[\s\S]{0,500}from_raw_parts"),
        ("possible user path byte loop", r"translate[\s\S]{0,500}(raw_ptr|CStr|from_utf8_unchecked|string\.push)"),
        ("wait/user pointer side effect", r"wait[\s\S]{0,800}(exit_code_ptr|translate::<i32>|dead_pid)"),
        ("signal old_action path", r"old_action[\s\S]{0,800}set_action"),
        ("panic-capable unwrap/assert", r"(\.unwrap\(\)|\.expect\(|panic!|assert!|assert_eq!)"),
        ("thread/process context operation", r"(fork|exec|thread_create|waittid|pthreads|context)"),
        ("build override/workspace/env path", r"(BASE_ADDRESS|TG_USER_DIR|ensure_workspace_table|CARGO_MANIFEST_DIR|OUT_DIR)"),
    ]
    for label, pattern in checks:
        if re.search(pattern, source_text, re.MULTILINE):
            signals.append(label)
    return signals


def _function_name_from_source(source_file):
    rel = extracted_relpath(source_file)
    return os.path.splitext(os.path.basename(rel))[0]


def _base_validation_record(
    bug_id,
    logic_result,
    function_class,
    status,
    evidence_type,
    command,
    exit_code,
    duration_seconds,
    trigger_summary,
    bug_kind=None,
    is_bug=None,
    false_positive_reason="",
):
    source_file = logic_result.get("function", "")
    status = normalize_status(status)
    evidence_type = normalize_evidence_type(evidence_type)
    bug_kind = normalize_bug_kind(bug_kind, function_class, status)
    if bug_kind == "none" and status == "inconclusive" and (
        function_class == "internal_helper" or evidence_type == "static"
    ):
        bug_kind = "static"
    if is_bug is None:
        is_bug = status == "confirmed" and bug_kind in {"runtime", "engineering"}
    return {
        "id": bug_id,
        "source_file": source_file,
        "function_name": _function_name_from_source(source_file),
        "function_class": function_class,
        "confirmation_status": status,
        "is_bug": is_bug,
        "bug_kind": bug_kind,
        "evidence_type": evidence_type,
        "probe_type": evidence_type,
        "command": command,
        "exit_code": exit_code,
        "duration_seconds": round(float(duration_seconds or 0), 3),
        "model": LLM_MODEL,
        "provider": LLM_PROVIDER,
        "trigger_summary": trigger_summary,
        "false_positive_reason": false_positive_reason,
    }


def _write_json_atomic(path, data):
    tmp_path = path + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def _write_minimal_validation_files(
    validation_dir,
    bug_id,
    logic_result,
    function_class,
    status,
    probe_type,
    command,
    exit_code,
    duration_seconds,
    trigger_summary,
):
    gaps = logic_result.get("gaps") or {}
    detail_rel = f"fm_agent/bug_validation/{bug_id}.md"
    detail_path = os.path.join(validation_dir, f"{bug_id}.md")
    record = _base_validation_record(
        bug_id,
        logic_result,
        function_class,
        status,
        probe_type,
        command,
        exit_code,
        duration_seconds,
        trigger_summary,
    )
    record.update({
        "attempts": 0,
        "probe_script": "",
        "detail_file": detail_rel,
        "probe_stdout": "",
    })

    detail = (
        f"# Bug Report: {record['function_name']}\n\n"
        f"**Source file:** `{record['source_file']}`\n"
        f"**Function class:** `{function_class}`\n"
        f"**Confirmation status:** `{record['confirmation_status']}`\n"
        f"**Evidence type:** `{record['evidence_type']}`\n"
        f"**Bug kind:** `{record['bug_kind']}`\n\n"
        "## Stage 1 Classification\n\n"
        "This result was classified before active validation. Non-runtime or "
        "static-only classes are recorded without inflating validated kernel bug counts.\n\n"
        "## Specification Claim\n\n"
        f"{gaps.get('spec_claim', '')}\n\n"
        "## Actual Behavior\n\n"
        f"{gaps.get('actual_behavior', '')}\n\n"
        "## Code Evidence\n\n"
        f"{gaps.get('code_evidence', '')}\n\n"
        "## Trigger Condition\n\n"
        f"{gaps.get('trigger_condition', '')}\n"
    )
    tmp_detail = detail_path + ".tmp"
    with open(tmp_detail, "w") as f:
        f.write(detail)
    os.replace(tmp_detail, detail_path)
    _write_json_atomic(os.path.join(validation_dir, f"{bug_id}.result.json"), record)


def _normalize_validation_result_file(
    result_path,
    logic_result,
    function_class,
    command,
    exit_code,
    duration_seconds,
    trigger_summary,
):
    try:
        with open(result_path, "r") as f:
            record = json.load(f)
    except (OSError, json.JSONDecodeError):
        record = {}

    bug_id = record.get("id") or os.path.basename(result_path).replace(".result.json", "")
    if "is_bug" in record and not record.get("confirmation_status"):
        if record.get("is_bug") is True:
            record["confirmation_status"] = "confirmed"
        elif record.get("is_bug") is False:
            record["confirmation_status"] = "not_confirmed"
        else:
            record["confirmation_status"] = "inconclusive"

    status = normalize_status(record.get("confirmation_status"))
    evidence_type = normalize_evidence_type(record.get("evidence_type") or record.get("probe_type"))
    bug_kind = normalize_bug_kind(record.get("bug_kind"), function_class, status)
    if bug_kind == "none" and status == "inconclusive" and evidence_type == "static":
        bug_kind = "static"
    is_bug = record.get("is_bug")
    if is_bug is None:
        is_bug = status == "confirmed" and bug_kind in {"runtime", "engineering"}

    base = _base_validation_record(
        bug_id,
        logic_result,
        function_class,
        status,
        evidence_type,
        record.get("command") or command,
        record.get("exit_code", exit_code),
        record.get("duration_seconds", duration_seconds),
        record.get("trigger_summary") or trigger_summary,
        bug_kind=bug_kind,
        is_bug=is_bug,
        false_positive_reason=record.get("false_positive_reason", ""),
    )
    base.update(record)
    base["confirmation_status"] = status
    base["evidence_type"] = evidence_type
    base["probe_type"] = evidence_type
    base["bug_kind"] = bug_kind
    base["is_bug"] = is_bug
    base["function_class"] = function_class
    base["model"] = LLM_MODEL
    base["provider"] = LLM_PROVIDER
    base["command"] = base.get("command") or command
    if base.get("exit_code") is None:
        base["exit_code"] = exit_code
    if not base.get("duration_seconds"):
        base["duration_seconds"] = round(float(duration_seconds or 0), 3)
    _write_json_atomic(result_path, base)


def _generate_validation_summary(proj_dir):
    """Scan bug_validation/*.result.json files and write summary.json."""
    validation_dir = os.path.join(proj_dir, "bug_validation")
    if not os.path.isdir(validation_dir):
        logging.info("No bug_validation directory found, skipping summary.")
        return

    bugs = []
    for fname in sorted(os.listdir(validation_dir)):
        if not fname.endswith(".result.json"):
            continue
        fpath = os.path.join(validation_dir, fname)
        try:
            with open(fpath, "r") as f:
                record = json.load(f)
            bugs.append(record)
        except (OSError, json.JSONDecodeError) as exc:
            logging.warning(f"Could not read {fpath}: {exc}")

    for record in bugs:
        record["confirmation_status"] = normalize_status(record.get("confirmation_status"))
        record["evidence_type"] = normalize_evidence_type(record.get("evidence_type") or record.get("probe_type"))
        record["probe_type"] = record["evidence_type"]
        record["bug_kind"] = normalize_bug_kind(
            record.get("bug_kind"),
            str(record.get("function_class", "")),
            record.get("confirmation_status"),
        )
        if (
            record["bug_kind"] == "none"
            and record["confirmation_status"] == "inconclusive"
            and record["evidence_type"] == "static"
        ):
            record["bug_kind"] = "static"

    status_order = {
        "confirmed": 0,
        "inconclusive": 1,
        "not_confirmed": 2,
        "error": 3,
    }
    bugs.sort(key=lambda b: (status_order.get(b.get("confirmation_status"), 7), b.get("id", "")))

    summary = summarize_records(bugs)
    start_epoch = os.environ.get("FMAGENT_RUN_START_EPOCH")
    wall_clock = None
    if start_epoch:
        try:
            wall_clock = round(time.time() - float(start_epoch), 3)
        except ValueError:
            wall_clock = None
    summary.update({
        "model": LLM_MODEL,
        "provider": LLM_PROVIDER,
        "wall_clock_seconds": wall_clock,
        "estimated_cost": None,
        "total_confirmed": summary["validated_bug_count"],
        "total_not_confirmed": summary["by_confirmation_status"].get("not_confirmed", 0),
        "total_error": summary["error_count"],
        "raw_confirmed_compat": summary["validated_bug_count"],
        "bugs": bugs,
    })

    summary_path = os.path.join(validation_dir, "summary.json")
    tmp_path = summary_path + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, summary_path)
    logging.info(f"Validation summary written to {summary_path}")
    logging.info(
        "  claimed: %s, confirmed: %s, static: %s, engineering: %s, inconclusive: %s, error: %s",
        summary["claimed_bug_count"],
        summary["validated_bug_count"],
        summary["static_finding_count"],
        summary["engineering_issue_count"],
        summary["inconclusive_count"],
        summary["error_count"],
    )
