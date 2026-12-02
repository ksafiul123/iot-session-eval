"""On-prem Site Adaptation Kit: dashboard.   Run:  streamlit run dashboard.py
Capture runs as a separate process (kit_cli.py run ...). The dashboard reads the local DB and controls labelling,
adaptation, model activation/rollback, aggregate export and the optional LLM advisor. Nothing leaves this machine
unless you press 'Send' in API mode (and then only the aggregate JSON shown on screen)."""
import json, os, subprocess, sys, time
from pathlib import Path
import numpy as np, pandas as pd, streamlit as st
from site_kit.store import Store
from site_kit.models import Registry
from site_kit import adapt as adapt_mod, export as export_mod, dash_logic as L

DATA = Path(os.environ.get("KIT_DATA", "kit_data"))
st.set_page_config(page_title="IoT Site Adaptation Kit", layout="wide")

@st.cache_resource
def get_store(): return Store(DATA / "flows.sqlite")
store = get_store(); reg = Registry(DATA / "models")
ss = st.session_state
ss.setdefault("proc", None); ss.setdefault("report", None); ss.setdefault("advice", None)
thr = st.sidebar.slider("Alert threshold", 0.05, 0.95, 0.5, 0.05)
page = st.sidebar.radio("Page", ["Live", "Capture & Label", "Adapt", "Export & Advisor"])
st.sidebar.caption(f"Active model: `{reg.index['active']}`")
st.sidebar.caption("Data folder: " + str(DATA.resolve()))

# ---------------------------------------------------------------- Live
if page == "Live":
    st.title("Live detection")
    c1, c2 = st.columns([2, 1])
    with c2:
        st.subheader("Traffic source")
        src = st.radio("Source", ["Replay demo", "Live interface"], horizontal=True)
        if src == "Replay demo":
            path = st.text_input("Flows file", "gotham_flows_labelled_t.parquet")
            speed = st.number_input("Speed (x real time)", 1.0, 1000.0, 50.0)
            skip = st.number_input("Start at flow #", 0, 10_000_000, 0, step=500)
            st.caption("Gotham file: the first ~2,000 flows are benign only; attacks follow. Long idle gaps are capped at 1 s.")
            if st.button("Start replay", disabled=ss.proc is not None):
                ss.proc = subprocess.Popen([sys.executable, "kit_cli.py", "--data", str(DATA), "run", "--replay", path, "--speed", str(speed), "--rebase", "--skip", str(int(skip))])
        else:
            iface = st.text_input("Interface", "wlan0")
            st.code(f"sudo {sys.executable} kit_cli.py --data {DATA} run --iface {iface}", language="bash")
            st.caption("Live capture needs root: run this in a terminal. The dashboard picks the flows up automatically.")
        if ss.proc is not None:
            if ss.proc.poll() is None:
                st.success(f"Replay running (pid {ss.proc.pid})")
                if st.button("Stop replay"): ss.proc.terminate(); ss.proc = None
            else: st.info("Replay finished"); ss.proc = None
    with c1:
        s = L.live_stats(store, thr)
        m = st.columns(3); m[0].metric("Flows total", f"{s['flows_total']:,}"); m[1].metric("Flows last 60 s", s["flows_last_60s"]); m[2].metric("Alerts last 60 s", s["alerts_last_60s"])
        ts = L.alert_timeseries(store, thr)
        if len(ts): st.line_chart(ts, height=260)
        truth = L.demo_truth(store, thr)
        if truth: st.caption(f"Replay ground truth (demo only, last 10 min): {truth}")
    st.subheader("Latest alerts (local view only)")
    st.dataframe(L.latest_alerts(store, thr), use_container_width=True, height=300)
    if st.toggle("Auto-refresh every 2 s", value=True): time.sleep(2); st.rerun()

# ---------------------------------------------------------------- Capture & Label
elif page == "Capture & Label":
    st.title("Capture & Label")
    st.caption("Mark live traffic with the big buttons; the accuracy below updates as flows arrive.")

    # ---- live labelling buttons ----
    open_w = [w for w in store.windows() if w["end_ms"] is None]
    cur = open_w[-1] if open_w else None
    if cur:
        who = "BENIGN" if cur["kind"] == "baseline" else f"ATTACK ({cur['attacker_ip'] or 'all flows'})"
        st.success(f"Marking **{who}** since {time.strftime('%H:%M:%S', time.localtime(cur['start_ms']/1000))}  (window {cur['id']})")
        if st.button("Stop marking", type="primary"): store.close_window(cur["id"]); st.rerun()
    else:
        c1, c2, c3 = st.columns([1, 1, 2])
        if c1.button("Mark BENIGN", use_container_width=True): store.open_window("baseline"); st.rerun()
        atk_ip = c3.text_input("Attacker IP (blank = mark ALL current flows as attack)", "10.10.10.102")
        if c2.button("Mark ATTACK", use_container_width=True):
            store.open_window("pentest", atk_ip, note=st.session_state.get("atk_note", "")); st.rerun()
        st.session_state["atk_note"] = c3.text_input("Attack type label (for the dataset)", st.session_state.get("atk_note", "scan"))

    # ---- live accuracy of the ACTIVE model ----
    st.subheader("Live accuracy (active model)")
    sb, nb, na = L.scoreboard(store, reg)
    if sb is None or sb.empty:
        st.info("No labelled flows yet. Press a button above while traffic is flowing.")
    else:
        row = sb[sb.active].iloc[0] if sb.active.any() else sb.iloc[0]
        m = st.columns(4)
        m[0].metric("Overall accuracy", f"{row.overall_acc*100:.1f}%")
        m[1].metric(f"Benign correct ({nb})", "-" if np.isnan(row.benign_correct) else f"{row.benign_correct*100:.1f}%")
        m[2].metric(f"Attack caught ({na})", "-" if np.isnan(row.attack_caught) else f"{row.attack_caught*100:.1f}%")
        m[3].metric("Balanced accuracy", f"{row.balanced_acc*100:.1f}%")

        # ---- before vs after: every model version on the SAME labelled flows ----
        st.subheader("Model scoreboard (same labelled data) — before vs after")
        disp = sb.copy()
        for c in ["benign_correct", "attack_caught", "overall_acc", "balanced_acc"]:
            disp[c] = (disp[c] * 100).round(1)
        disp["model"] = disp.apply(lambda r: ("\u2b50 " if r["active"] else "") + r["model"], axis=1)
        st.dataframe(disp.drop(columns=["active"]).rename(columns={
            "benign_correct": "benign %", "attack_caught": "attack %", "overall_acc": "overall %", "balanced_acc": "balanced %"}),
            use_container_width=True, hide_index=True)
        st.caption("v001 = original model (before). Edited versions = after weight editing. Same flows, so the columns compare fairly.")

    st.divider()
    st.subheader("Windows")
    st.dataframe(L.window_table(store), use_container_width=True)

    # ---- build dataset + reset ----
    st.divider(); c1, c2 = st.columns(2)
    with c1:
        if st.button("Build labelled dataset"):
            df = store.labelled_dataset(); out = DATA / "lab_dataset.csv"; df.to_csv(out, index=False)
            st.success(f"{len(df)} flows -> {out}")
    with c2:
        st.markdown("**Reset (for a new video take)**")
        if st.checkbox("I want to delete captured data"):
            if st.button("Delete ALL flows + labels"): store.clear_all(); st.rerun()
            if st.button("Clear labels only (keep flows)"): store.clear_labels(); st.rerun()

# ---------------------------------------------------------------- Adapt
elif page == "Adapt":
    st.title("Adapt the model on this machine")
    vers = list(reg.index["versions"]); base = st.selectbox("Base model", vers, index=vers.index(reg.index["active"]) if reg.index["active"] in vers else 0)
    k = st.number_input("K_PRIOR (forest edits: how strongly the original leaf is kept)", 1.0, 50.0, 5.0)
    if st.button("Run adaptation (does NOT activate)"):
        with st.spinner("Building and guarding candidates..."):
            ss.report = adapt_mod.adapt(store, reg, dict(np.load(DATA / "reference.npz")), k=k, base_version=base)
            (DATA / "last_adaptation.json").write_text(json.dumps(ss.report, indent=2, default=str))
    rep = ss.report or (json.loads((DATA / "last_adaptation.json").read_text()) if (DATA / "last_adaptation.json").exists() else None)
    if rep:
        if rep.get("status") != "ok": st.error(rep)
        else:
            st.write(f"Labelled flows {rep['labelled_flows']} (attack {rep['attack_flows']}) | edit {rep['edit_flows']} | holdout {rep['holdout_flows']}")
            st.dataframe(L.report_table(rep), use_container_width=True)
            if rep.get("selected"):
                st.success(f"Best safe candidate: {rep['selected']} -> saved as {rep['new_version']}")
                if st.button(f"Activate {rep['new_version']}"): reg.activate(rep["new_version"]); st.rerun()
            else: st.warning("No candidate passed the guard. Collect a longer or more varied capture.")
    st.divider(); c1, c2 = st.columns(2)
    if c1.button("Roll back to previous model"):
        try: st.success(f"Active -> {reg.rollback()}")
        except ValueError as e: st.error(str(e))
    c2.json(reg.index)

# ---------------------------------------------------------------- Export & Advisor
else:
    st.title("Export aggregate metrics & LLM advisor")
    last = json.loads((DATA / "last_adaptation.json").read_text()) if (DATA / "last_adaptation.json").exists() else None
    agg = export_mod.aggregate(store, reg, last, threshold=thr)
    st.subheader("Exactly what can leave this machine"); st.json(agg)
    st.download_button("Download aggregate JSON", json.dumps(agg, indent=2), "aggregate_metrics.json", "application/json")
    st.subheader("LLM advisor (the model is ALWAYS edited locally; the LLM only recommends)")
    prompt = L.advisor_prompt(agg)
    mode = st.radio("Mode", ["Manual (copy-paste into claude.ai)", "API (needs ANTHROPIC_API_KEY)"], horizontal=True)
    if mode.startswith("Manual"):
        st.code(prompt, language="text"); reply = st.text_area("Paste the reply here")
    else:
        st.code(prompt, language="text"); reply = ""
        if not os.environ.get("ANTHROPIC_API_KEY"): st.info("No ANTHROPIC_API_KEY set: API mode unavailable (a Pro plan does not include API usage).")
        elif st.checkbox("I have checked the JSON above and want to send it") and st.button("Send"):
            with st.spinner("Asking..."): reply = L.call_claude_api(prompt)
            st.code(reply)
    if reply:
        try:
            ss.advice = L.parse_advice(reply); st.json(ss.advice)
        except Exception as e: st.error(f"Could not read the reply: {e}")
    adv = ss.advice
    if adv:
        d = adv["decision"]
        if d == "activate" and last and last.get("new_version"):
            if st.button(f"Apply: activate {last['new_version']}"): reg.activate(last["new_version"]); st.success("activated")
        elif d == "rollback":
            if st.button("Apply: roll back"): st.success(f"Active -> {reg.rollback()}")
        elif d == "collect_more": st.info(adv.get("capture_advice", "Collect more capture"))
        if adv.get("suggested_k"): st.caption(f"Suggested K_PRIOR = {adv['suggested_k']} (use it on the Adapt page and re-run)")
