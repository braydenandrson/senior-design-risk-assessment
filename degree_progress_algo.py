import json
from pathlib import Path

CATALOG_FILE = "ece_course_data.json"
STUDENT_FILE = "student_data.json"

"""
Loads the catalog JSON and returns:
    - index: course_code → course data
    - all_ece_required: the 'All ECE Required' section
    - section_by_name: mapping of section name → section data
"""
def load_catalog(path: str):
    with open(path, "r", encoding="utf-8") as f:
        sections = json.load(f)

    index = {}
    all_ece_required = None
    section_by_name = {}

    for sec in sections:
        name = sec.get("section", "")
        section_by_name[name] = sec
        if name == "All ECE Required":
            all_ece_required = sec

        for key in ("core_classes", "additional_electives"):
            for c in sec.get(key, []):
                index[c["class"]] = c

    if all_ece_required is None:
        raise ValueError("No 'All ECE Required' section found in catalog.")

    return index, all_ece_required, section_by_name


def load_student(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def total_hours(codes, index):
    return sum(index[c]["credit_hours"] for c in codes if c in index)


"""
    Pretty-print a list of course codes.

    If 'taken' is provided (a set of course codes), each course is annotated as:
      [X] = already taken
      [ ] = not yet taken
"""
def describe_courses(codes, index, taken=None):
    if not codes:
        return "  (none)"

    lines = []
    for code in codes:
        course = index.get(code)
        if taken is not None:
            status = "[X]" if code in taken else "[ ]"
        else:
            status = None

        if course:
            line = f"{code}: {course['name']} ({course['credit_hours']} hrs)"
        else:
            line = code

        if status is not None:
            lines.append(f"  {status} {line}")
        else:
            lines.append(f"  - {line}")
    return "\n".join(lines)


"""Very lightweight prereq check: only enforces prereqs that are
    actual course codes we know in the catalog."""
def prereqs_satisfied(course, taken, index):
    for p in course.get("prereq", []):
        # Handle "X or Y" text
        if " or " in p:
            options = [opt.strip() for opt in p.split(" or ")]
            real_opts = [o for o in options if o in index]
            if real_opts and not any(o in taken for o in real_opts):
                return False
        else:
            if p in index and p not in taken:
                return False
    return True


"""
    Infer the tech-core tag prefix (e.g., 'csns', 'eic', 'caes', etc.)
    from tags like 'csns_core', 'csns_advanced_math', 'csns_core_lab', etc.
"""
def detect_prefix(core_courses, additional_electives):
    suffixes = (
        "advanced_math",
        "core",
        "core_lab",
        "required_elective",
        "core_pool1",
        "core_pool2",
    )
    prefixes = set()
    for c in core_courses + additional_electives:
        for t in c.get("tag", []):
            for suf in suffixes:
                ending = "_" + suf
                if t.endswith(ending) and "_" in t:
                    prefixes.add(t[: -len(ending)])
    if len(prefixes) == 1:
        return prefixes.pop()
    if len(prefixes) == 0:
        return None
    # If something is weird, just pick one deterministically
    return sorted(prefixes)[0]


def group_min_hours(codes, index):
    """Minimum hours needed if you must take at least 1 course in 'codes'."""
    hours = [index[c]["credit_hours"] for c in codes if c in index]
    return min(hours) if hours else 0


def group_completed_hours(codes, taken, index):
    """Total hours actually completed from 'codes'."""
    return sum(index[c]["credit_hours"] for c in codes if c in taken and c in index)


def compute_group_hours(codes, taken, index):
    """
    Helper for groups where you must take at least one course:
    returns (required_hours, completed_hours_capped_at_required).
    """
    req = group_min_hours(codes, index)
    done = min(group_completed_hours(codes, taken, index), req)
    return req, done


# ---- Main analysis logic ---------------------------------------------


ELECTIVE_COURSE_TARGET = 3
ELECTIVE_HOURS_TARGET = 9  # minimum hours from tech-core electives


def analyze_progress(student, index, all_ece_required, section_by_name):
    taken = set(student["taken_courses"])
    tech_core_name = student["tech_core"]

    tech_sec = section_by_name.get(tech_core_name)
    if tech_sec is None:
        raise ValueError(f"Tech core '{tech_core_name}' not found in catalog.")

    # ---------- All-ECE required ----------
    all_req_codes = [c["class"] for c in all_ece_required.get("core_classes", [])]
    all_req_hours = total_hours(all_req_codes, index)

    all_done_codes = [c for c in all_req_codes if c in taken]
    all_done_hours = total_hours(all_done_codes, index)

    all_left_codes = [c for c in all_req_codes if c not in taken]
    all_left_hours = total_hours(all_left_codes, index)

    # ---------- Tech core required (tag-based) ----------
    core_courses = tech_sec.get("core_classes", [])
    addl_electives_full = tech_sec.get("additional_electives", [])

    prefix = detect_prefix(core_courses, addl_electives_full)
    if prefix is None:
        raise ValueError(
            f"Could not infer tag prefix for tech core '{tech_core_name}'. "
            "Make sure the JSON has tags like '<prefix>_core', '<prefix>_advanced_math', etc."
        )

    def has_tag(course, suffix):
        return f"{prefix}_{suffix}" in course.get("tag", [])

    # Category codes
    adv_math = [c["class"] for c in core_courses if has_tag(c, "advanced_math")]
    core_lab = [c["class"] for c in core_courses if has_tag(c, "core_lab")]
    core_pool1 = [c["class"] for c in core_courses if has_tag(c, "core_pool1")]
    core_pool2 = [c["class"] for c in core_courses if has_tag(c, "core_pool2")]

    # "Core" overall = pool1 + pool2 (advanced math and labs shown separately)
    core_only = sorted(set(core_pool1 + core_pool2))

    # Required elective group for this tech core (could be in core or electives)
    req_elec_codes = sorted(
        {
            c["class"]
            for c in core_courses + addl_electives_full
            if has_tag(c, "required_elective")
        }
    )

    # Tech-core electives = additional electives that are NOT "required_elective"
    electives_all = sorted(
        {
            c["class"]
            for c in addl_electives_full
            if c["class"] not in req_elec_codes
        }
    )

    # Hours for core categories, assuming: need 1 advanced math, 1 from pool1,
    # 1 from pool2, and 1 lab (if those categories exist).
    adv_req_hours, adv_done_hours = compute_group_hours(adv_math, taken, index)
    pool1_req_hours, pool1_done_hours = compute_group_hours(core_pool1, taken, index)
    pool2_req_hours, pool2_done_hours = compute_group_hours(core_pool2, taken, index)
    lab_req_hours, lab_done_hours = compute_group_hours(core_lab, taken, index)

    core_hours_required = (
        adv_req_hours + pool1_req_hours + pool2_req_hours + lab_req_hours
    )
    core_hours_completed = (
        adv_done_hours + pool1_done_hours + pool2_done_hours + lab_done_hours
    )

    # Required elective group: must take at least one
    if req_elec_codes:
        req_elec_hours_required, req_elec_hours_completed = compute_group_hours(
            req_elec_codes, taken, index
        )
        req_elec_left_hours = max(
            0, req_elec_hours_required - req_elec_hours_completed
        )
        req_elec_taken = [c for c in req_elec_codes if c in taken]
        req_elec_left = [c for c in req_elec_codes if c not in taken]
    else:
        req_elec_hours_required = 0
        req_elec_hours_completed = 0
        req_elec_left_hours = 0
        req_elec_taken = []
        req_elec_left = []

    # Tech-core electives: 3 courses, minimum 9 hours
    electives_taken = [c for c in electives_all if c in taken]
    electives_done_count = len(electives_taken)
    electives_done_hours = total_hours(electives_taken, index)

    electives_left_count = max(0, ELECTIVE_COURSE_TARGET - electives_done_count)
    electives_left_hours = max(0, ELECTIVE_HOURS_TARGET - electives_done_hours)

    # Overall tech-core hours & completion
    tech_hours_required = (
        core_hours_required + req_elec_hours_required + ELECTIVE_HOURS_TARGET
    )
    tech_hours_completed = (
        core_hours_completed
        + req_elec_hours_completed
        + min(electives_done_hours, ELECTIVE_HOURS_TARGET)
    )
    tech_completion_pct = (
        100.0 * tech_hours_completed / tech_hours_required
        if tech_hours_required > 0
        else 0.0
    )

    # Next possible classes (prereqs satisfied, not yet taken)
    # Include:
    #   - advanced math
    #   - core pools
    #   - core lab
    #   - required elective options
    #   - tech-core electives
    #   - All-ECE-required courses
    candidate_codes = set(
        adv_math
        + core_only
        + core_lab
        + req_elec_codes
        + electives_all
        + all_req_codes
    )

    next_classes = []
    for code in candidate_codes:
        if code in taken or code not in index:
            continue
        course = index[code]
        if prereqs_satisfied(course, taken, index):
            next_classes.append(code)

    next_classes.sort()

    return {
        "taken": taken,
        "tech_core_name": tech_core_name,
        "all_ece": {
            "required_codes": all_req_codes,
            "required_hours": all_req_hours,
            "completed_codes": all_done_codes,
            "completed_hours": all_done_hours,
            "left_codes": all_left_codes,
            "left_hours": all_left_hours,
        },
        "tech_core": {
            "adv_math": adv_math,
            "core": core_only,
            "core_lab": core_lab,
            "core_pools": {
                "pool1": core_pool1,
                "pool2": core_pool2,
            },
            "required_elective": {
                "options": req_elec_codes,
                "taken": req_elec_taken,
                "left": req_elec_left,
                "hours_required": req_elec_hours_required,
                "hours_completed": req_elec_hours_completed,
                "hours_left": req_elec_left_hours,
            },
            "electives": {
                "all": electives_all,
                "taken": electives_taken,
                "count_done": electives_done_count,
                "count_left": electives_left_count,
                "hours_done": electives_done_hours,
                "hours_left": electives_left_hours,
            },
            "hours_required_total": tech_hours_required,
            "hours_completed_total": tech_hours_completed,
            "completion_pct": tech_completion_pct,
        },
        "next_classes": next_classes,
    }


# ---- Pretty printing -------------------------------------------------


def print_taken_remaining(title, all_codes, taken, index):
    """Print '<title> - taken' and '<title> - remaining' blocks."""
    taken_codes = [c for c in all_codes if c in taken]
    left_codes = [c for c in all_codes if c not in taken]

    print(f"{title} - taken:")
    print(describe_courses(taken_codes, index, taken))
    print(f"{title} - remaining:")
    print(describe_courses(left_codes, index, taken))
    print()


def print_report(result, index):
    all_ece = result["all_ece"]
    tech = result["tech_core"]
    taken = result["taken"]

    # ---- Overall summary ----
    total_required = all_ece["required_hours"] + tech["hours_required_total"]
    total_completed = all_ece["completed_hours"] + tech["hours_completed_total"]
    total_left = max(0, total_required - total_completed)
    total_pct = 100.0 * total_completed / total_required if total_required > 0 else 0.0

    print("==================================================")
    print("Overall degree progress (ECE required + tech core)")
    print("==================================================")
    print(f"Total required hours : {total_required}")
    print(f"Completed hours      : {total_completed}")
    print(f"Remaining hours      : {total_left}")
    print(f"Overall completion   : {total_pct:.1f}%")
    print()

    # ---- All ECE required ----
    print("==================================================")
    print("Required ECE courses for all students")
    print("==================================================")
    all_ece_pct = (
        100.0 * all_ece["completed_hours"] / all_ece["required_hours"]
        if all_ece["required_hours"] > 0
        else 0.0
    )
    print(f"Total required hours : {all_ece['required_hours']}")
    print(f"Completed hours      : {all_ece['completed_hours']}")
    print(f"Remaining hours      : {all_ece['left_hours']}")
    print(f"Completion           : {all_ece_pct:.1f}%")
    print("Completed classes:")
    print(describe_courses(all_ece["completed_codes"], index, taken))
    print("Remaining classes:")
    print(describe_courses(all_ece["left_codes"], index, taken))
    print()

    # ---- Tech core breakdown ----
    print("==================================================")
    print(f"Tech core: {result['tech_core_name']}")
    print("==================================================")
    print(f"Total tech-core hours required : {tech['hours_required_total']}")
    print(f"Total tech-core hours done     : {tech['hours_completed_total']}")
    print(f"Tech-core completion           : {tech['completion_pct']:.1f}%")
    print()

    # Advanced math
    adv_all = tech["adv_math"]
    print_taken_remaining("Advanced math", adv_all, taken, index)

    # Core courses (pool1 + pool2) – only show remaining if that pool is not yet satisfied
    core_all = tech["core"]
    core_taken = [c for c in core_all if c in taken]

    core_pools = tech.get("core_pools", {})
    pool1_codes = core_pools.get("pool1", [])
    pool2_codes = core_pools.get("pool2", [])

    def pool_needs_more(codes):
        # If there is no requirement (no courses in this pool), treat it as satisfied
        req = group_min_hours(codes, index)
        if req == 0:
            return False
        done = group_completed_hours(codes, taken, index)
        return done < req

    needed_codes = set()
    if pool_needs_more(pool1_codes):
        needed_codes.update(pool1_codes)
    if pool_needs_more(pool2_codes):
        needed_codes.update(pool2_codes)

    # Only show remaining courses from pools that are not yet satisfied
    core_left = [c for c in core_all if c in needed_codes and c not in taken]

    print("Core courses - taken:")
    print(describe_courses(core_taken, index, taken))
    print("Core courses - remaining:")
    print(describe_courses(core_left, index, taken))
    print()

    # Core lab
    lab_all = tech["core_lab"]
    print_taken_remaining("Core lab", lab_all, taken, index)

    # Required elective group
    print("Required elective (take at least one):")
    print("Options:")
    print(describe_courses(tech["required_elective"]["options"], index, taken))
    print("Taken:")
    print(describe_courses(tech["required_elective"]["taken"], index, taken))
    print("Still needed:")
    print(describe_courses(tech["required_elective"]["left"], index, taken))
    print(
        f"Hours (required / completed / remaining): "
        f"{tech['required_elective']['hours_required']} / "
        f"{tech['required_elective']['hours_completed']} / "
        f"{tech['required_elective']['hours_left']}"
    )
    print()

    # Tech-core electives – only show what the student actually took
    print("Tech-core electives taken:")
    print(describe_courses(tech["electives"]["taken"], index, taken))
    print()
    print(f"Elective courses done : {tech['electives']['count_done']}")
    print(f"Elective courses left : {tech['electives']['count_left']}")
    print(f"Elective hours done   : {tech['electives']['hours_done']}")
    print(f"Elective hours needed : {tech['electives']['hours_left']}")
    print()

    # Next classes
    print("==================================================")
    print("Possible next classes (prereqs satisfied, not taken)")
    print("==================================================")
    print(describe_courses(result["next_classes"], index, taken))


# ---- Entry point -----------------------------------------------------


def main():
    index, all_ece_required, section_by_name = load_catalog(CATALOG_FILE)
    student = load_student(STUDENT_FILE)
    result = analyze_progress(student, index, all_ece_required, section_by_name)
    print_report(result, index)


if __name__ == "__main__":
    main()
