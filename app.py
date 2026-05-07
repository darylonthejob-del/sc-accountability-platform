"""
AI-Assisted School Accountability & Readiness Platform — Phase 1
South Carolina High School Accountability Readiness Tool
"""

import streamlit as st
import pandas as pd
import numpy as np
import io
from datetime import datetime

# ─── Authentication ───────────────────────────────────────────────────────────
def check_password():
    """Returns True if the user has entered the correct password."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    st.markdown(
        """
        <div style="text-align:center; padding: 60px 20px;">
            <h1 style="color:#1B3A5C;">🔒 AI-Assisted School Accountability Platform</h1>
            <p style="color:#555; font-size:1.1em;">This is a private, authorized-access-only application.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("login_form"):
        password = st.text_input("Enter Access Password", type="password")
        submitted = st.form_submit_button("Login")
        if submitted:
            if password == st.secrets.get("APP_PASSWORD", "SCAccountability2026!"):
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Incorrect password. Access denied.")
    return False


# ─── Column Standardization ──────────────────────────────────────────────────
COLUMN_MAPPING = {
    "student_name": ["student name", "student", "name", "full name"],
    "student_id": ["student id", "id", "student number", "state id"],
    "grade": ["grade", "grade level"],
    "teacher": ["teacher", "instructor", "homeroom"],
    "subject": ["subject", "course", "test subject", "eocep course"],
    "assessment": ["assessment", "test", "exam", "test name"],
    "score": ["score", "scale score", "eocep score", "overall score"],
    "school": ["school"],
    "class_period": ["class period", "period"],
    "iready_reading_level": ["iready reading level", "iready reading", "reading level"],
    "iready_math_level": ["iready math level", "iready math", "math level"],
    "iready_reading_score": ["iready reading score", "iready reading scale score"],
    "iready_math_score": ["iready math score", "iready math scale score"],
    "sat_score": ["sat", "sat score", "sat composite"],
    "act_score": ["act", "act score", "act composite"],
    "psat_score": ["psat", "psat 8/9", "psat score"],
    "ap_score": ["ap score", "ap"],
    "dual_enrollment_credits": ["dual enrollment credits", "de credits", "college credits"],
    "cte_completer": ["cte completer", "cte", "completer"],
    "industry_credential": ["industry credential", "credential", "certification"],
    "asvab_score": ["asvab", "asvab score"],
    "attendance_rate": ["attendance rate", "attendance %", "ada", "attendance"],
    "chronic_absence_flag": ["chronic absence flag", "chronic absence", "chronically absent"],
    "multilingual_learner_flag": ["multilingual learner flag", "ml flag", "ell", "el flag"],
    "access_composite_score": ["access", "access composite", "access score", "access composite score"],
    "iep_swd_flag": ["iep/swd flag", "iep flag", "swd flag", "iep", "swd"],
    "economically_disadvantaged_flag": ["economically disadvantaged flag", "ed flag", "free/reduced lunch", "frl"],
}


def standardize_columns(df):
    """Standardize column names based on known variations."""
    df.columns = [c.strip().lower() for c in df.columns]
    rename_map = {}
    for standard_name, variations in COLUMN_MAPPING.items():
        for col in df.columns:
            if col in variations:
                rename_map[col] = standard_name
                break
    df = df.rename(columns=rename_map)
    return df


# ─── Module 1: EOCEP Readiness Engine ────────────────────────────────────────
EOCEP_COURSES = ["Algebra 1", "English 2", "Biology 1", "U.S. History and the Constitution"]


def classify_eocep(score, target, bubble_range):
    """Classify EOCEP readiness."""
    if pd.isna(score):
        return "Missing / Needs Data Review", "Data Review", "Verify course enrollment, test record, transfer status, or data upload issue."
    score = float(score)
    if score >= target:
        return (
            "Likely Proficient",
            "Low Risk",
            "Maintain grade-level rigor, assign periodic review, monitor before testing window.",
        )
    elif score >= (target - bubble_range):
        return (
            "Bubble Student - High Priority",
            "Moderate Risk / High Leverage",
            "Immediate targeted intervention, weekly skill checks, small-group review, test-readiness practice.",
        )
    else:
        return (
            "Below Proficiency Target",
            "High Risk",
            "Intensive remediation, prerequisite skill support, double-block or intervention block consideration.",
        )


def run_eocep_module(df, target, bubble_range):
    """Run EOCEP readiness analysis."""
    results = []
    for _, row in df.iterrows():
        status, risk, action = classify_eocep(row.get("score"), target, bubble_range)
        results.append(
            {
                **row.to_dict(),
                "EOCEP Readiness Status": status,
                "EOCEP Risk Level": risk,
                "EOCEP Recommended Action": action,
            }
        )
    return pd.DataFrame(results)


# ─── Module 2: iReady Readiness Engine ───────────────────────────────────────
IREADY_LEVEL_MAP = {
    "3 or more grade levels below": "Intensive Intervention",
    "2 grade levels below": "Foundational Support",
    "1 grade level below": "Strategic Support",
    "on grade level": "On Track",
    "above grade level": "Enrichment",
}


def classify_iready_level(level_str):
    """Classify iReady based on text level."""
    if pd.isna(level_str):
        return "No Data"
    level_lower = str(level_str).strip().lower()
    for key, classification in IREADY_LEVEL_MAP.items():
        if key in level_lower:
            return classification
    return "Unknown Level"


def classify_iready_score(score, target, bubble_range):
    """Classify iReady based on numeric score."""
    if pd.isna(score):
        return "No Data", "N/A"
    score = float(score)
    if score >= target:
        return "On/Above Target", "Low Risk"
    elif score >= (target - bubble_range):
        return "Bubble - Near Target", "Moderate Risk"
    else:
        return "Below Target", "High Risk"


def run_iready_module(df, reading_target, math_target, bubble_range):
    """Run iReady readiness analysis."""
    results = df.copy()

    # Text-based classification
    if "iready_reading_level" in results.columns:
        results["iReady Reading Classification"] = results["iready_reading_level"].apply(classify_iready_level)
    if "iready_math_level" in results.columns:
        results["iReady Math Classification"] = results["iready_math_level"].apply(classify_iready_level)

    # Score-based classification
    if "iready_reading_score" in results.columns:
        classifications = results["iready_reading_score"].apply(
            lambda x: classify_iready_score(x, reading_target, bubble_range)
        )
        results["iReady Reading Score Status"] = classifications.apply(lambda x: x[0])
        results["iReady Reading Risk"] = classifications.apply(lambda x: x[1])

    if "iready_math_score" in results.columns:
        classifications = results["iready_math_score"].apply(
            lambda x: classify_iready_score(x, math_target, bubble_range)
        )
        results["iReady Math Score Status"] = classifications.apply(lambda x: x[0])
        results["iReady Math Risk"] = classifications.apply(lambda x: x[1])

    return results


# ─── Module 3: College & Career Readiness ────────────────────────────────────
CCR_THRESHOLDS = {
    "sat_score": 1010,
    "act_score": 20,
    "psat_score": 460,
    "asvab_score": 31,
}


def assess_ccr(row):
    """Assess College & Career Readiness for a student."""
    pathways = []
    ccr_met = False

    # SAT/ACT/PSAT pathway
    if pd.notna(row.get("sat_score")) and float(row.get("sat_score", 0)) >= CCR_THRESHOLDS["sat_score"]:
        pathways.append("SAT Benchmark Met")
        ccr_met = True
    if pd.notna(row.get("act_score")) and float(row.get("act_score", 0)) >= CCR_THRESHOLDS["act_score"]:
        pathways.append("ACT Benchmark Met")
        ccr_met = True
    if pd.notna(row.get("psat_score")) and float(row.get("psat_score", 0)) >= CCR_THRESHOLDS["psat_score"]:
        pathways.append("PSAT On Track")
        ccr_met = True

    # AP pathway
    if pd.notna(row.get("ap_score")) and float(row.get("ap_score", 0)) >= 3:
        pathways.append("AP Score 3+")
        ccr_met = True

    # Dual Enrollment
    if pd.notna(row.get("dual_enrollment_credits")) and float(row.get("dual_enrollment_credits", 0)) >= 6:
        pathways.append("Dual Enrollment (6+ credits)")
        ccr_met = True

    # CTE Completer
    cte_val = str(row.get("cte_completer", "")).strip().lower()
    if cte_val in ["yes", "y", "1", "true", "completer"]:
        pathways.append("CTE Completer")
        ccr_met = True

    # Industry Credential
    cred_val = str(row.get("industry_credential", "")).strip().lower()
    if cred_val not in ["", "nan", "none", "no", "n", "0", "false"]:
        pathways.append(f"Industry Credential: {row.get('industry_credential')}")
        ccr_met = True

    # ASVAB
    if pd.notna(row.get("asvab_score")) and float(row.get("asvab_score", 0)) >= CCR_THRESHOLDS["asvab_score"]:
        pathways.append("ASVAB Qualifying Score")
        ccr_met = True

    status = "CCR Met" if ccr_met else "CCR Not Yet Met"
    pathway_str = "; ".join(pathways) if pathways else "No qualifying pathway identified"

    return status, pathway_str


def run_ccr_module(df):
    """Run College & Career Readiness analysis."""
    results = df.copy()
    ccr_data = results.apply(assess_ccr, axis=1)
    results["CCR Status"] = ccr_data.apply(lambda x: x[0])
    results["CCR Pathways"] = ccr_data.apply(lambda x: x[1])
    return results


# ─── Module 4: Bubble Student Identification ─────────────────────────────────
def identify_bubble_students(eocep_df, iready_df):
    """Cross-module bubble student identification."""
    bubble_students = set()

    # EOCEP bubbles
    if "EOCEP Readiness Status" in eocep_df.columns:
        eocep_bubbles = eocep_df[eocep_df["EOCEP Readiness Status"] == "Bubble Student - High Priority"]
        if "student_id" in eocep_bubbles.columns:
            bubble_students.update(eocep_bubbles["student_id"].dropna().unique())

    # iReady bubbles
    for col in ["iReady Reading Score Status", "iReady Math Score Status"]:
        if col in iready_df.columns:
            iready_bubbles = iready_df[iready_df[col] == "Bubble - Near Target"]
            if "student_id" in iready_bubbles.columns:
                bubble_students.update(iready_bubbles["student_id"].dropna().unique())

    return bubble_students


# ─── Module 5: Intervention Grouping ─────────────────────────────────────────
def create_intervention_groups(df, eocep_df):
    """Create intervention groups based on risk levels."""
    groups = {
        "Tier 3 - Intensive": [],
        "Tier 2 - Targeted": [],
        "Tier 1 - Universal": [],
        "Data Review Needed": [],
    }

    if "EOCEP Risk Level" in eocep_df.columns:
        for _, row in eocep_df.iterrows():
            risk = row.get("EOCEP Risk Level", "")
            student_info = {
                "Student Name": row.get("student_name", "Unknown"),
                "Student ID": row.get("student_id", ""),
                "Grade": row.get("grade", ""),
                "Subject": row.get("subject", ""),
                "Score": row.get("score", ""),
                "Risk Level": risk,
            }
            if risk == "High Risk":
                groups["Tier 3 - Intensive"].append(student_info)
            elif risk == "Moderate Risk / High Leverage":
                groups["Tier 2 - Targeted"].append(student_info)
            elif risk == "Low Risk":
                groups["Tier 1 - Universal"].append(student_info)
            else:
                groups["Data Review Needed"].append(student_info)

    return groups


# ─── Module 6: Export Leadership Workbook ─────────────────────────────────────
def generate_workbook(df, eocep_df, iready_df, ccr_df, intervention_groups, bubble_ids):
    """Generate a multi-sheet Excel leadership workbook."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        workbook = writer.book

        # Formatting
        header_format = workbook.add_format(
            {"bold": True, "bg_color": "#1B3A5C", "font_color": "white", "border": 1}
        )
        risk_high = workbook.add_format({"bg_color": "#FFCCCC"})
        risk_mod = workbook.add_format({"bg_color": "#FFFFCC"})
        risk_low = workbook.add_format({"bg_color": "#CCFFCC"})

        # Sheet 1: Executive Summary
        summary_data = {
            "Metric": [
                "Total Students in Dataset",
                "Total Records Processed",
                "EOCEP Records Analyzed",
                "Bubble Students Identified",
                "CCR Met Count",
                "Report Generated",
            ],
            "Value": [
                df["student_id"].nunique() if "student_id" in df.columns else len(df),
                len(df),
                len(eocep_df),
                len(bubble_ids),
                len(ccr_df[ccr_df["CCR Status"] == "CCR Met"]) if "CCR Status" in ccr_df.columns else 0,
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ],
        }
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name="Executive Summary", index=False, startrow=1)
        ws = writer.sheets["Executive Summary"]
        ws.write(0, 0, "AI-Assisted School Accountability & Readiness Platform - Leadership Report", header_format)

        # Sheet 2: EOCEP Readiness
        if not eocep_df.empty:
            eocep_export = eocep_df.copy()
            export_cols = [c for c in ["student_name", "student_id", "grade", "subject", "score",
                                        "EOCEP Readiness Status", "EOCEP Risk Level", "EOCEP Recommended Action"]
                          if c in eocep_export.columns]
            eocep_export[export_cols].to_excel(writer, sheet_name="EOCEP Readiness", index=False)

        # Sheet 3: iReady Readiness
        if not iready_df.empty:
            iready_cols = [c for c in iready_df.columns if c.startswith("iReady") or c in ["student_name", "student_id", "grade"]]
            if iready_cols:
                iready_df[iready_cols].to_excel(writer, sheet_name="iReady Readiness", index=False)

        # Sheet 4: College & Career Readiness
        if not ccr_df.empty and "CCR Status" in ccr_df.columns:
            ccr_cols = [c for c in ["student_name", "student_id", "grade", "CCR Status", "CCR Pathways"]
                        if c in ccr_df.columns]
            ccr_df[ccr_cols].drop_duplicates().to_excel(writer, sheet_name="College Career Readiness", index=False)

        # Sheet 5: Bubble Students
        if bubble_ids and "student_id" in df.columns:
            bubble_df = df[df["student_id"].isin(bubble_ids)].drop_duplicates(subset=["student_id"])
            bubble_cols = [c for c in ["student_name", "student_id", "grade", "teacher", "subject", "score"]
                          if c in bubble_df.columns]
            if bubble_cols:
                bubble_df[bubble_cols].to_excel(writer, sheet_name="Bubble Students", index=False)

        # Sheet 6: Intervention Groups
        for group_name, students in intervention_groups.items():
            if students:
                group_df = pd.DataFrame(students)
                safe_name = group_name[:31]  # Excel sheet name limit
                group_df.to_excel(writer, sheet_name=safe_name, index=False)

        # Sheet 7: Full Data
        df.to_excel(writer, sheet_name="Full Dataset", index=False)

    output.seek(0)
    return output


# ─── Main Application ─────────────────────────────────────────────────────────
def main():
    st.set_page_config(
        page_title="AI-Assisted School Accountability & Readiness Platform",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Custom CSS
    st.markdown(
        """
        <style>
        .main-header {
            background: linear-gradient(135deg, #1B3A5C 0%, #2C5F8A 100%);
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        .main-header h1 {
            color: white;
            margin: 0;
            font-size: 1.8em;
        }
        .main-header p {
            color: #B8D4E8;
            margin: 5px 0 0 0;
            font-size: 1.1em;
        }
        .metric-card {
            background: #f8f9fa;
            border-left: 4px solid #1B3A5C;
            padding: 15px;
            border-radius: 5px;
            margin: 10px 0;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        .stTabs [data-baseweb="tab"] {
            padding: 10px 20px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Authentication gate
    if not check_password():
        return

    # Header
    st.markdown(
        """
        <div class="main-header">
            <h1>📊 AI-Assisted School Accountability & Readiness Platform</h1>
            <p>Phase 1: Turn student assessment data into accountability-focused intervention and readiness reports.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ─── Sidebar Configuration ────────────────────────────────────────────────
    with st.sidebar:
        st.header("⚙️ Configuration")

        st.subheader("EOCEP Settings")
        eocep_target = st.number_input("EOCEP Proficiency Target", value=70, min_value=0, max_value=100)
        eocep_bubble = st.number_input("EOCEP Bubble Range", value=5, min_value=1, max_value=20)

        st.subheader("iReady Settings")
        iready_reading_target = st.number_input("iReady Reading Target", value=600, min_value=0, max_value=900)
        iready_math_target = st.number_input("iReady Math Target", value=600, min_value=0, max_value=900)
        iready_bubble = st.number_input("iReady Bubble Range", value=20, min_value=1, max_value=100)

        st.subheader("CCR Thresholds")
        st.caption("Adjust College & Career Readiness benchmarks")
        ccr_sat = st.number_input("SAT Benchmark", value=1010, min_value=400, max_value=1600)
        ccr_act = st.number_input("ACT Benchmark", value=20, min_value=1, max_value=36)

        st.markdown("---")
        st.caption(f"Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        if st.button("🚪 Logout"):
            st.session_state.authenticated = False
            st.rerun()

    # Update CCR thresholds
    CCR_THRESHOLDS["sat_score"] = ccr_sat
    CCR_THRESHOLDS["act_score"] = ccr_act

    # ─── File Upload ──────────────────────────────────────────────────────────
    st.subheader("📁 Upload Student Data")
    st.markdown(
        """
        Upload an Excel (.xlsx) or CSV file containing student-level academic and readiness data.
        The platform will automatically detect and standardize common column name variations.
        """
    )

    uploaded_file = st.file_uploader(
        "Choose a file",
        type=["xlsx", "xls", "csv"],
        help="Accepted formats: Excel (.xlsx, .xls) or CSV (.csv)",
    )

    if uploaded_file is None:
        st.info("👆 Please upload a student data file to begin analysis.")

        # Show expected columns
        with st.expander("📋 Expected Column Names (click to expand)"):
            st.markdown("**Required Columns:**")
            st.markdown("- Student Name, Student ID, Grade, Subject/Course, Assessment, Score")
            st.markdown("\n**Optional Columns:**")
            st.markdown(
                "- Teacher, School, iReady Reading/Math Level, SAT/ACT/PSAT Score, "
                "AP Score, Dual Enrollment Credits, CTE Completer, Industry Credential, "
                "ASVAB Score, Attendance Rate, and more."
            )
            st.markdown("\n*The platform accepts common column name variations automatically.*")
        return

    # ─── Load and Process Data ────────────────────────────────────────────────
    try:
        if uploaded_file.name.endswith(".csv"):
            df = pd.read_csv(uploaded_file)
        else:
            df = pd.read_excel(uploaded_file)
    except Exception as e:
        st.error(f"Error reading file: {e}")
        return

    # Standardize columns
    df = standardize_columns(df)

    st.success(f"✅ File loaded successfully: **{len(df)} records** with **{len(df.columns)} columns**")

    # Show detected columns
    with st.expander("🔍 Detected & Standardized Columns"):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Standardized columns found:**")
            for col in df.columns:
                st.markdown(f"- `{col}`")

    # ─── Run Analysis ─────────────────────────────────────────────────────────
    st.markdown("---")

    # Determine which records are EOCEP-relevant
    eocep_df = df.copy()
    if "subject" in df.columns:
        eocep_mask = df["subject"].str.lower().str.strip().isin([c.lower() for c in EOCEP_COURSES])
        if eocep_mask.any():
            eocep_df = df[eocep_mask].copy()

    # Run modules
    eocep_results = run_eocep_module(eocep_df, eocep_target, eocep_bubble)
    iready_results = run_iready_module(df, iready_reading_target, iready_math_target, iready_bubble)
    ccr_results = run_ccr_module(df)
    bubble_ids = identify_bubble_students(eocep_results, iready_results)
    intervention_groups = create_intervention_groups(df, eocep_results)

    # ─── Display Results in Tabs ──────────────────────────────────────────────
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
        ["📊 Dashboard", "🎯 EOCEP Readiness", "📖 iReady", "🎓 College & Career", "⚠️ Bubble Students", "📋 Interventions"]
    )

    # TAB 1: Executive Dashboard
    with tab1:
        st.subheader("Executive Dashboard")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            total_students = df["student_id"].nunique() if "student_id" in df.columns else len(df)
            st.metric("Total Students", total_students)
        with col2:
            st.metric("EOCEP Records", len(eocep_results))
        with col3:
            st.metric("Bubble Students", len(bubble_ids))
        with col4:
            ccr_met = len(ccr_results[ccr_results["CCR Status"] == "CCR Met"]) if "CCR Status" in ccr_results.columns else 0
            st.metric("CCR Met", ccr_met)

        # EOCEP Summary Chart
        if "EOCEP Readiness Status" in eocep_results.columns:
            st.subheader("EOCEP Readiness Distribution")
            status_counts = eocep_results["EOCEP Readiness Status"].value_counts()
            col1, col2 = st.columns([2, 1])
            with col1:
                import plotly.express as px
                fig = px.pie(
                    values=status_counts.values,
                    names=status_counts.index,
                    color=status_counts.index,
                    color_discrete_map={
                        "Likely Proficient": "#28a745",
                        "Bubble Student - High Priority": "#ffc107",
                        "Below Proficiency Target": "#dc3545",
                        "Missing / Needs Data Review": "#6c757d",
                    },
                    title="EOCEP Readiness Status Distribution",
                )
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
            with col2:
                st.dataframe(status_counts.reset_index().rename(columns={"index": "Status", "EOCEP Readiness Status": "Status", "count": "Count"}))

        # CCR Summary
        if "CCR Status" in ccr_results.columns:
            st.subheader("College & Career Readiness Summary")
            ccr_counts = ccr_results.drop_duplicates(subset=["student_id"] if "student_id" in ccr_results.columns else None)["CCR Status"].value_counts()
            col1, col2 = st.columns([2, 1])
            with col1:
                fig2 = px.bar(
                    x=ccr_counts.index,
                    y=ccr_counts.values,
                    color=ccr_counts.index,
                    color_discrete_map={"CCR Met": "#28a745", "CCR Not Yet Met": "#dc3545"},
                    title="CCR Status Distribution",
                    labels={"x": "Status", "y": "Count"},
                )
                fig2.update_layout(height=350, showlegend=False)
                st.plotly_chart(fig2, use_container_width=True)
            with col2:
                st.dataframe(ccr_counts.reset_index().rename(columns={"index": "Status", "CCR Status": "Status", "count": "Count"}))

    # TAB 2: EOCEP Readiness
    with tab2:
        st.subheader("🎯 EOCEP Readiness Analysis")
        st.markdown(f"**Proficiency Target:** {eocep_target} | **Bubble Range:** {eocep_bubble} points below target")

        if "EOCEP Readiness Status" in eocep_results.columns:
            # Filter options
            status_filter = st.multiselect(
                "Filter by Status",
                options=eocep_results["EOCEP Readiness Status"].unique(),
                default=eocep_results["EOCEP Readiness Status"].unique(),
            )
            filtered = eocep_results[eocep_results["EOCEP Readiness Status"].isin(status_filter)]

            display_cols = [c for c in ["student_name", "student_id", "grade", "subject", "score",
                                         "EOCEP Readiness Status", "EOCEP Risk Level", "EOCEP Recommended Action"]
                           if c in filtered.columns]
            st.dataframe(filtered[display_cols], use_container_width=True, height=400)

            # By subject breakdown
            if "subject" in eocep_results.columns:
                st.subheader("EOCEP Readiness by Subject")
                subject_summary = eocep_results.groupby(["subject", "EOCEP Readiness Status"]).size().reset_index(name="Count")
                fig = px.bar(subject_summary, x="subject", y="Count", color="EOCEP Readiness Status",
                             barmode="group", title="Readiness by EOCEP Subject",
                             color_discrete_map={
                                 "Likely Proficient": "#28a745",
                                 "Bubble Student - High Priority": "#ffc107",
                                 "Below Proficiency Target": "#dc3545",
                                 "Missing / Needs Data Review": "#6c757d",
                             })
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No EOCEP data detected. Ensure your file contains Subject and Score columns.")

    # TAB 3: iReady
    with tab3:
        st.subheader("📖 iReady Readiness Analysis")
        st.markdown(f"**Reading Target:** {iready_reading_target} | **Math Target:** {iready_math_target} | **Bubble Range:** {iready_bubble}")

        iready_cols = [c for c in iready_results.columns if "iReady" in c or "iready" in c]
        if iready_cols:
            display_cols = ["student_name", "student_id", "grade"] + iready_cols
            display_cols = [c for c in display_cols if c in iready_results.columns]
            st.dataframe(iready_results[display_cols].drop_duplicates(), use_container_width=True, height=400)

            # Classification summary
            for col in ["iReady Reading Classification", "iReady Math Classification",
                        "iReady Reading Score Status", "iReady Math Score Status"]:
                if col in iready_results.columns:
                    st.subheader(f"{col} Distribution")
                    counts = iready_results[col].value_counts()
                    fig = px.bar(x=counts.index, y=counts.values, title=col,
                                 labels={"x": "Classification", "y": "Count"})
                    st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No iReady data detected. Ensure your file contains iReady Reading/Math Level or Score columns.")

    # TAB 4: College & Career Readiness
    with tab4:
        st.subheader("🎓 College & Career Readiness Tracking")

        if "CCR Status" in ccr_results.columns:
            ccr_filter = st.selectbox("Filter", ["All", "CCR Met", "CCR Not Yet Met"])
            if ccr_filter != "All":
                ccr_display = ccr_results[ccr_results["CCR Status"] == ccr_filter]
            else:
                ccr_display = ccr_results

            display_cols = [c for c in ["student_name", "student_id", "grade", "CCR Status", "CCR Pathways"]
                           if c in ccr_display.columns]
            st.dataframe(ccr_display[display_cols].drop_duplicates(), use_container_width=True, height=400)

            # Pathway breakdown
            st.subheader("CCR Pathway Distribution")
            all_pathways = []
            for pathways_str in ccr_results["CCR Pathways"].dropna():
                if pathways_str != "No qualifying pathway identified":
                    for p in pathways_str.split(";"):
                        all_pathways.append(p.strip())
            if all_pathways:
                pathway_counts = pd.Series(all_pathways).value_counts()
                fig = px.bar(x=pathway_counts.index, y=pathway_counts.values,
                             title="CCR Pathways Achieved", labels={"x": "Pathway", "y": "Count"})
                fig.update_layout(xaxis_tickangle=-45)
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Upload data with SAT, ACT, AP, CTE, or other CCR indicators to see results.")

    # TAB 5: Bubble Students
    with tab5:
        st.subheader("⚠️ Bubble Student Identification")
        st.markdown(
            """
            Bubble students are those scoring just below proficiency targets — they represent the
            **highest-leverage intervention opportunity** for improving school accountability metrics.
            """
        )

        if bubble_ids:
            st.metric("Total Bubble Students Identified", len(bubble_ids))
            if "student_id" in df.columns:
                bubble_df = df[df["student_id"].isin(bubble_ids)].drop_duplicates(subset=["student_id"])
                display_cols = [c for c in ["student_name", "student_id", "grade", "teacher", "subject", "score"]
                               if c in bubble_df.columns]
                st.dataframe(bubble_df[display_cols], use_container_width=True, height=400)
        else:
            st.info("No bubble students identified with current threshold settings. Adjust the bubble range in the sidebar.")

    # TAB 6: Intervention Groups
    with tab6:
        st.subheader("📋 Intervention Grouping")

        for group_name, students in intervention_groups.items():
            with st.expander(f"**{group_name}** ({len(students)} students)"):
                if students:
                    st.dataframe(pd.DataFrame(students), use_container_width=True)
                else:
                    st.info("No students in this group.")

    # ─── Export Section ───────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📥 Export Leadership Workbook")
    st.markdown("Download a comprehensive multi-sheet Excel report for leadership review.")

    workbook = generate_workbook(df, eocep_results, iready_results, ccr_results, intervention_groups, bubble_ids)

    filename = f"Accountability_Readiness_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    st.download_button(
        label="📥 Download Leadership Workbook (Excel)",
        data=workbook,
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )


if __name__ == "__main__":
    main()
