"""
app/streamlit_app.py
Updated with:
  - Minor course recommendation based on major
  - Minor selection dropdown
  - Minor-specific course planning
  - All existing features preserved
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import httpx
import json

API = "http://localhost:8000"

st.set_page_config(
    page_title="Course Planning Assistant",
    page_icon="🎓",
    layout="wide",
)

for k, v in {
    "token": None, "user_id": None, "username": None,
    "mode": None, "session_id": None, "messages": [],
    "index_ready": False,
    "selected_minor": "",
    "minor_recommendations": "",
    "available_minors": [],
    "minor_plan": "",
    "show_minor_plan": False,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v


def api_post(path, data=None, files=None, auth=True):
    h = {}
    if auth and st.session_state.token:
        h["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        if files:
            r = httpx.post(f"{API}{path}", files=files, headers=h, timeout=600)
        else:
            r = httpx.post(f"{API}{path}", json=data, headers=h, timeout=600)
        return r.json(), r.status_code
    except Exception as e:
        return {"detail": str(e)}, 500

def api_get(path):
    try:
        r = httpx.get(f"{API}{path}",
                      headers={"Authorization": f"Bearer {st.session_state.token}"},
                      timeout=30)
        return r.json(), r.status_code
    except Exception as e:
        return {"detail": str(e)}, 500


# ══════════════════════════════════════════════════════════════
# PAGE: AUTH
# ══════════════════════════════════════════════════════════════
def show_auth():
    st.title("🎓 Course Planning Assistant")
    st.markdown("AI-powered academic advisor grounded in **your catalog**. Runs locally.")
    st.markdown("---")
    tab_login, tab_reg = st.tabs(["Login", "Create Account"])

    with tab_login:
        with st.form("login"):
            u = st.text_input("Username")
            p = st.text_input("Password", type="password")
            if st.form_submit_button("Login", type="primary"):
                try:
                    r = httpx.post(f"{API}/api/auth/login",
                                   data={"username": u, "password": p}, timeout=15)
                    if r.status_code == 200:
                        d = r.json()
                        st.session_state.token    = d["access_token"]
                        st.session_state.user_id  = d["user_id"]
                        st.session_state.username = d["username"]
                        st.rerun()
                    else:
                        st.error(r.json().get("detail", "Login failed"))
                except Exception as e:
                    st.error(f"Cannot connect to backend: {e}")

    with tab_reg:
        with st.form("register"):
            nu = st.text_input("Username", key="ru")
            ne = st.text_input("Email",    key="re")
            np = st.text_input("Password", type="password", key="rp")
            if st.form_submit_button("Create Account", type="primary"):
                resp, code = api_post("/api/auth/register",
                                      {"username": nu, "email": ne, "password": np},
                                      auth=False)
                if code == 200:
                    st.session_state.token    = resp["access_token"]
                    st.session_state.user_id  = resp["user_id"]
                    st.session_state.username = resp["username"]
                    st.rerun()
                else:
                    st.error(resp.get("detail", "Registration failed"))


# ══════════════════════════════════════════════════════════════
# PAGE: MODE SELECTOR
# ══════════════════════════════════════════════════════════════
def show_mode_selector():
    st.title(f"Welcome, {st.session_state.username}! 👋")
    st.subheader("How would you like to plan your courses?")
    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 📂 Upload My Catalog")
        st.markdown(
            "Upload your university's course catalog.\n\n"
            " Accurate for your university\n\n"
            " Includes minor recommendations\n\n"
            " Documents saved for future sessions"
        )
        if st.button("Use My Catalog →", type="primary", use_container_width=True):
            st.session_state.mode = "upload"
            st.rerun()

    with col2:
        st.markdown("### 🌐 General Planning")
        st.markdown(
            "Use MIT OpenCourseWare as reference.\n\n"
            " No upload needed\n\n"
            " Includes minor recommendations\n\n"
            " 34 course/program pages scraped"
        )
        if st.button("Use General Planning →", use_container_width=True):
            st.session_state.mode = "general"
            st.rerun()

    with st.sidebar:
        st.markdown(f"**Logged in as:** {st.session_state.username}")
        if st.button("Logout"):
            for k in ["token","user_id","username","mode","session_id",
                      "messages","index_ready","selected_minor",
                      "minor_recommendations","available_minors"]:
                st.session_state[k] = None
            st.session_state.messages       = []
            st.session_state.available_minors = []
            st.rerun()


# ══════════════════════════════════════════════════════════════
# PAGE: UPLOAD
# ══════════════════════════════════════════════════════════════
def show_upload_page():
    _sidebar()
    st.title("📂 Upload Your Course Catalog")
    st.caption("Accepted: PDF, HTML, TXT — course catalog, program requirements, policies")

    status, code = api_get("/api/docs/status")
    if code == 200 and status.get("indexed"):
        st.success(
            f" Index ready — {status['chunk_count']} chunks "
            f"from {status['doc_count']} file(s)"
        )
        for doc in status.get("docs", []):
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"📄 `{doc['filename']}`")
            if c2.button("Remove", key=doc["doc_id"]):
                api_post(f"/api/docs/{doc['doc_id']}", data=None)
                st.rerun()
        st.markdown("---")
        if st.button(" Proceed to Ask Questions →", type="primary"):
            st.session_state.index_ready = True
            st.rerun()

    files = st.file_uploader(
        "Drop files here",
        type=["pdf", "html", "htm", "txt"],
        accept_multiple_files=True,
    )
    if files and st.button("⚙️ Upload & Build Index", type="primary"):
        with st.spinner(f"Uploading {len(files)} file(s)..."):
            tuples = [("files", (f.name, f.read(), f.type)) for f in files]
            r = httpx.post(
                f"{API}/api/docs/upload", files=tuples,
                headers={"Authorization": f"Bearer {st.session_state.token}"},
                timeout=120,
            )
            if r.status_code != 200:
                st.error(r.json().get("detail", "Upload failed"))
                return
        with st.spinner("Building index (1-3 min)..."):
            resp, code = api_post("/api/docs/build-index", data={})
            if code == 200:
                st.success(f"Index built! {resp.get('chunks', 0)} chunks ready.")
                st.session_state.index_ready = True
                st.rerun()
            else:
                st.error(resp.get("detail", "Index build failed"))


# ══════════════════════════════════════════════════════════════
# PAGE: MAIN CHAT
# ══════════════════════════════════════════════════════════════
def show_query_page():
    _sidebar()
    st.title("🎓 Course Planning Assistant")
    mode_label = " My Catalog" if st.session_state.mode == "upload" else "🌐 General (MIT OCW)"
    st.caption(f"Mode: {mode_label} | Model: {os.getenv('OLLAMA_MODEL','tinyllama')}")

    # ── TABS: Course Plan | Minor Advisor ─────────────────────
    tab_main, tab_minor = st.tabs(["📚 Course Planning", "🎯 Minor Advisor"])

    # ══════════════════════════════════════════════════════════
    # TAB 1: MAIN COURSE PLANNING
    # ══════════════════════════════════════════════════════════
    with tab_main:
        # Student profile
        with st.expander(" Your Student Profile", expanded=True):
            c1, c2, c3 = st.columns(3)
            program   = c1.text_input("Program / Major", placeholder="e.g. CSE")
            batch     = c2.text_input("Batch Year",       placeholder="e.g. 2022")
            semester  = c3.text_input("Target Semester",  placeholder="e.g. Fall 2026")
            c4, c5    = st.columns(2)
            credits   = c4.number_input("Max Credits", min_value=0, max_value=30, value=18)
            completed = c5.text_input("Completed Courses",
                                       placeholder="e.g. CS101 (A), MATH101 (B+)")

            # Show selected minor in profile if any
            if st.session_state.selected_minor:
                st.info(f" Selected Minor: **{st.session_state.selected_minor}** "
                        f"— minor courses will be included in your plan")

        # Chat history
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # Example questions
        with st.expander("💡 Example questions"):
            examples = [
                "What subjects should I take for Fall 2026?",
                "What are the prerequisites for Data Structures?",
                "I completed CS101 (A) and MATH101 (B+). What can I take next?",
                "Give me a full semester plan with my minor included.",
                "What is the policy on repeating a failed course?",
                "Is Database Systems available if I have completed Algorithms?",
            ]
            cols = st.columns(2)
            for i, ex in enumerate(examples):
                if cols[i % 2].button(ex, key=f"ex_{i}"):
                    st.session_state["_prefill"] = ex
                    st.rerun()

        prefill = st.session_state.pop("_prefill", "")
        query   = st.chat_input("Ask your course planning question...")
        if prefill and not query:
            query = prefill

        if query:
            st.session_state.messages.append({"role": "user", "content": query})
            with st.chat_message("user"):
                st.markdown(query)

            with st.chat_message("assistant"):
                with st.spinner("Planning... (15-40 seconds)"):
                    ctx = []
                    if program:   ctx.append(f"Program: {program}")
                    if batch:     ctx.append(f"Batch: {batch}")
                    if semester:  ctx.append(f"Semester: {semester}")
                    if credits:   ctx.append(f"Max Credits: {credits}")
                    if completed: ctx.append(f"Completed: {completed}")
                    student_context = "\n".join(ctx)

                    payload = {
                        "query":             query,
                        "mode":              st.session_state.mode,
                        "session_id":        st.session_state.session_id,
                        "program":           program   or None,
                        "batch_year":        batch     or None,
                        "semester":          semester  or None,
                        "max_credits":       credits   if credits > 0 else None,
                        "completed_courses": completed or None,
                        "selected_minor":    st.session_state.selected_minor or None,
                    }
                    resp, code = api_post("/api/query", payload)
                    if code == 200:
                        result = resp.get("result", "No result.")
                        st.session_state.session_id = resp.get("session_id")
                        st.markdown(result)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": result}
                        )
                        st.download_button(
                            "⬇️ Download Plan",
                            data=f"QUERY:\n{query}\n\nPLAN:\n{result}",
                            file_name="course_plan.txt",
                        )
                    else:
                        err = resp.get("detail", "Error.")
                        st.error(err)

    # ══════════════════════════════════════════════════════════
    # TAB 2: MINOR ADVISOR
    # ══════════════════════════════════════════════════════════
    with tab_minor:
        st.subheader(" Minor Course Advisor")
        st.markdown(
            "Enter your major to get personalized minor recommendations. "
            "Select a minor to see a detailed course plan."
        )

        col1, col2 = st.columns([2, 1])
        major_input = col1.text_input(
            "Your Major",
            placeholder="e.g. Computer Science, CSE, Electrical Engineering",
            key="minor_major_input"
        )

        if col2.button(" Get Minor Recommendations", type="primary",
                       use_container_width=True):
            if not major_input:
                st.warning("Please enter your major first.")
            else:
                with st.spinner("Finding best minors for your major..."):
                    # Call backend minor recommendation endpoint
                    resp, code = api_post("/api/minor/recommend", {
                        "major": major_input,
                        "mode":  st.session_state.mode,
                    })
                    if code == 200:
                        st.session_state.minor_recommendations = resp.get("recommendations", "")
                        st.session_state.available_minors      = resp.get("available_minors", [])
                    else:
                        st.error(resp.get("detail", "Could not get recommendations."))

        # Show recommendations
        if st.session_state.minor_recommendations:
            st.markdown("---")
            st.markdown(st.session_state.minor_recommendations)

            st.markdown("---")
            st.subheader("Select Your Minor")

            minors = st.session_state.available_minors or []
            if minors:
                col1, col2 = st.columns([3, 1])
                chosen = col1.selectbox(
                    "Choose a minor to plan courses for:",
                    options=["-- Select --"] + minors,
                    key="minor_selectbox"
                )

                if col2.button(" Select This Minor", use_container_width=True):
                    if chosen != "-- Select --":
                        st.session_state.selected_minor   = chosen
                        st.session_state.show_minor_plan  = True
                        st.success(
                            f"Minor selected: **{chosen}**. "
                            "Go to Course Planning tab — your plan will now include this minor!"
                        )
                    else:
                        st.warning("Please select a minor from the dropdown.")

                # Clear minor button
                if st.session_state.selected_minor:
                    if st.button(" Clear Minor Selection"):
                        st.session_state.selected_minor  = ""
                        st.session_state.show_minor_plan = False
                        st.rerun()

        # Minor course plan
        if st.session_state.selected_minor and st.session_state.show_minor_plan:
            st.markdown("---")
            st.subheader(f" Course Plan for {st.session_state.selected_minor} Minor")

            if st.button(" Generate Minor Course Plan"):
                with st.spinner(f"Building plan for {st.session_state.selected_minor} minor..."):
                    resp, code = api_post("/api/minor/plan", {
                        "major":  major_input or "Computer Science",
                        "minor":  st.session_state.selected_minor,
                        "mode":   st.session_state.mode,
                    })
                    if code == 200:
                        st.session_state.minor_plan = resp.get("plan", "")
                    else:
                        st.error(resp.get("detail", "Could not generate minor plan."))

            if st.session_state.minor_plan:
                st.markdown(st.session_state.minor_plan)
                st.download_button(
                    "⬇️ Download Minor Plan",
                    data=st.session_state.minor_plan,
                    file_name=f"minor_plan_{st.session_state.selected_minor}.txt",
                )


def _sidebar():
    with st.sidebar:
        st.markdown(f"**User:** {st.session_state.username}")
        m = st.session_state.mode
        st.markdown(f"**Mode:** {' My Catalog' if m == 'upload' else '🌐 General'}")
        if st.session_state.selected_minor:
            st.markdown(f"**Minor:**  {st.session_state.selected_minor}")

        if st.session_state.mode == "upload" and st.button("← Back to Upload"):
            st.session_state.index_ready = False
            st.rerun()
        if st.button("← Change Mode"):
            st.session_state.mode        = None
            st.session_state.index_ready = False
            st.session_state.messages    = []
            st.rerun()
        if st.button(" New Conversation"):
            st.session_state.session_id = None
            st.session_state.messages   = []
            st.rerun()
        if st.button("Logout"):
            for k in ["token","user_id","username","mode","session_id",
                      "messages","index_ready","selected_minor",
                      "minor_recommendations","available_minors","minor_plan"]:
                st.session_state[k] = None
            st.session_state.messages        = []
            st.session_state.available_minors = []
            st.rerun()

        st.markdown("---")
        st.subheader("Past sessions")
        rows, code = api_get("/api/sessions")
        if code == 200:
            for s in (rows or [])[:5]:
                label = f"{s['mode']} · {s['updated_at'][:10]}\n{s.get('preview','')[:35]}..."
                if st.button(label, key=s["session_id"]):
                    st.session_state.session_id = s["session_id"]
                    st.session_state.messages   = []
                    st.rerun()


# ══════════════════════════════════════════════════════════════
# ROUTER
# ══════════════════════════════════════════════════════════════
if   not st.session_state.token:
    show_auth()
elif st.session_state.mode is None:
    show_mode_selector()
elif st.session_state.mode == "upload" and not st.session_state.index_ready:
    show_upload_page()
else:
    show_query_page()