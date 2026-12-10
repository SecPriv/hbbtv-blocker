"""Aggregate the answers of the HbbTV privacy user survey.

The survey ran twice; both exports (tab-separated, UTF-16) have the same questions
in a different column order, described by LAYOUT_V1 and LAYOUT_V2 below. Answers
of both rounds are summed into one set of counters, written per questionnaire page:

    data_first_page_merged.json ... data_seventh_page_merged.json, data_all_merged.json

Pages: 1 TV ownership, 2 risk awareness, 3 HbbTV notifications, 4 risk scenarios,
5 privacy policies, 6 preferences, 7 demographics. Pages 2-6 count only participants
who could use Internet features on a TV (see is_eligible).

Example:
    python3 analyze_survey.py --v1 data_survey_2.csv \
        --v2 data_2022/data_hbbtv-privacy_2022-11-15_15-44.csv --out-dir results/
"""

import argparse
import csv
import json
from pathlib import Path

# Column index of each question in the CSV export. Ranges are consecutive columns.
LAYOUT_V1 = {
    "skip_rows": 3,  # header + 2 test answers
    "owns_tv": 6, "no_tv_reasons": 8, "no_tv_other_text": 16,
    "can_use_internet": 17, "do_use_internet": 18, "would_use_internet": 19,
    "scenario_risk": 20, "scenario_explanation": 28,
    "choice_matrix": 36, "important_features": 37,
    "read_privacy_policy": 38, "easy_to_read": 39, "privacy_policy_on_tv": 40,
    "read_privacy_policy_tv": 41, "collected_data": 42,
    "aware_of_risks": 43, "risk_count": 44, "measure_count": 49,
    "seen_notifications": 53, "notification_source": 54, "hbbtv_problems": 55,
    "age": 56, "gender": 57, "expertise": 58,
}
LAYOUT_V2 = {
    "skip_rows": 3,  # 2 header rows + 1 test answer
    "owns_tv": 56, "no_tv_reasons": 58, "no_tv_other_text": 66,
    "can_use_internet": 67, "do_use_internet": 68, "would_use_internet": 69,
    "scenario_risk": 23, "scenario_explanation": 31,
    "choice_matrix": 9, "important_features": 10,
    "read_privacy_policy": 51, "easy_to_read": 52, "privacy_policy_on_tv": 53,
    "read_privacy_policy_tv": 54, "collected_data": 55,
    "aware_of_risks": 39, "risk_count": 40, "measure_count": 45,
    "seen_notifications": 11, "notification_source": 12, "hbbtv_problems": 13,
    "age": 6, "gender": 7, "expertise": 8,
}

# Answer codes -> labels. Codes not listed are counted under `default` (or ignored if None).
YES_MAYBE_NO = ({"1": "yes", "2": "maybe", "3": "no"}, "no_answer")
YES_NO_MAYBE = ({"1": "yes", "2": "no", "3": "maybe"}, "no_answer")
YES_NO = ({"1": "yes", "2": "no"}, "no_answer")
CAN_USE_INTERNET = ({"1": "yes_smart_tv", "2": "yes_satellitar", "3": "yes_do_not_know_the_name",
                     "4": "do_not_know", "5": "no"}, "no_answer")
NOTIFICATION_SOURCE = ({"1": "internet", "2": "tv_signal", "3": "both", "4": "no_idea"}, None)
HBBTV_PROBLEMS = ({"1": "yes_security", "2": "yes_privacy", "6": "both", "3": "maybe", "5": "no"}, None)
READ_FREQUENCY = ({"1": "always", "2": "most_times", "3": "some_times", "4": "rarely", "5": "never"}, None)
EASY_TO_READ = ({"1": "always", "2": "most_times", "3": "some_times", "4": "never", "5": "not_read"}, None)
SCALE_1_TO_5 = ({str(i): str(i) for i in range(1, 6)}, None)
GENDER = ({"1": "female", "2": "male"}, "other")

# Reasons for not owning a TV: one checkbox column each ("2" = ticked), in this order.
NO_TV_REASONS = ["too_expensive", "no_time", "not_interesting", "privacy", "security",
                 "want_to_buy", "reason_not_specified", "other"]
WANTS_TO_BUY = NO_TV_REASONS.index("want_to_buy")
SCENARIOS = 8


def zeros(*keys):
    return {key: 0 for key in keys}


def empty_results():
    """Counters for every page, with keys in the order of the published result files."""
    scenario = lambda: {"risk": zeros("1", "2", "3", "4", "5"), "explanation": []}
    per_person = lambda: zeros("0", "1", "2", "3", "4", "5")
    return {
        "first": {"TV_yes": 0, "TV_no": 0,
                  "Reasons_TV_no": {**zeros(*NO_TV_REASONS[:-1]), "other": []},
                  "can_use_internet": zeros(*CAN_USE_INTERNET[0].values(), "no_answer"),
                  "do_use_internet": zeros("yes", "maybe", "no", "no_answer"),
                  "would_use_internet": zeros("yes", "maybe", "no", "no_answer")},
        "second": {"aware_of_security_and_privacy_risks": zeros("yes", "no", "no_answer"),
                   "identified_risks": [], "number_of_identified_risks_per_person": per_person(),
                   "security_measures": [], "number_of_security_measures_per_person": per_person()},
        "third": {"have_seen_hbbtv_notifications": zeros("yes", "no", "maybe", "no_answer"),
                  "where_it_comes_from": zeros("internet", "tv_signal", "both", "no_idea"),
                  "problems": zeros("yes_security", "yes_privacy", "both", "maybe", "no")},
        "fourth": {f"scenario_{i}": scenario() for i in range(1, SCENARIOS + 1)},
        "fifth": {"read_privacy_policy": zeros(*READ_FREQUENCY[0].values()),
                  "easy_to_read": zeros(*EASY_TO_READ[0].values()),
                  "privacy_policy_on_tv": zeros("yes", "no", "maybe"),
                  "read_privacy_policy_tv": zeros("yes", "no", "no_answer"),
                  "collected_data": []},
        "sixth": {"choice_matrix": zeros("1", "2", "3", "4", "5"), "important_features": []},
        "seventh": {"ages": [], "gender": zeros("male", "female", "other"), "expertise": []},
    }


def count(counters, answer, codes):
    mapping, default = codes
    label = mapping.get(answer, default)
    if label is not None:
        counters[label] = counters.get(label, 0) + 1


def is_eligible(row, col):
    """Pages 2-6 are analysed only for people who (would) use Internet on a TV:
    excluded are those who would not use such features, and non-owners not planning to buy a TV."""
    if row[col["would_use_internet"]] == "3":
        return False
    no_tv = row[col["owns_tv"]] == "2"
    wants_to_buy = row[col["no_tv_reasons"] + WANTS_TO_BUY] == "2"
    return not (no_tv and not wants_to_buy)


def add_free_text_list(row, count_col, per_person, answers):
    """A question asking for the number of items (0-5) followed by one text column per item."""
    n = row[count_col]
    if not n:
        return
    per_person[n] = per_person.get(n, 0) + 1
    answers.extend(row[count_col + 1: count_col + 1 + int(n)])


def add_row(row, col, r):
    # Page 1: TV ownership and Internet use
    p1 = r["first"]
    if row[col["owns_tv"]] == "1":
        p1["TV_yes"] += 1
        count(p1["can_use_internet"], row[col["can_use_internet"]], CAN_USE_INTERNET)
        count(p1["do_use_internet"], row[col["do_use_internet"]], YES_MAYBE_NO)
        count(p1["would_use_internet"], row[col["would_use_internet"]], YES_MAYBE_NO)
    elif row[col["owns_tv"]] == "2":
        p1["TV_no"] += 1
        for i, reason in enumerate(NO_TV_REASONS):
            if row[col["no_tv_reasons"] + i] == "2":
                if reason == "other":
                    p1["Reasons_TV_no"]["other"].append(row[col["no_tv_other_text"]])
                else:
                    p1["Reasons_TV_no"][reason] += 1

    if is_eligible(row, col):
        # Page 2: awareness of risks and protective measures
        p2 = r["second"]
        count(p2["aware_of_security_and_privacy_risks"], row[col["aware_of_risks"]], YES_NO)
        add_free_text_list(row, col["risk_count"], p2["number_of_identified_risks_per_person"],
                           p2["identified_risks"])
        add_free_text_list(row, col["measure_count"], p2["number_of_security_measures_per_person"],
                           p2["security_measures"])

        # Page 3: HbbTV notifications
        p3 = r["third"]
        count(p3["have_seen_hbbtv_notifications"], row[col["seen_notifications"]], YES_MAYBE_NO)
        count(p3["where_it_comes_from"], row[col["notification_source"]], NOTIFICATION_SOURCE)
        count(p3["problems"], row[col["hbbtv_problems"]], HBBTV_PROBLEMS)

        # Page 4: perceived risk (1-5) and explanation for each scenario
        for i in range(SCENARIOS):
            scenario = r["fourth"][f"scenario_{i + 1}"]
            count(scenario["risk"], row[col["scenario_risk"] + i], SCALE_1_TO_5)
            scenario["explanation"].append(row[col["scenario_explanation"] + i])

        # Page 5: privacy policies
        p5 = r["fifth"]
        count(p5["read_privacy_policy"], row[col["read_privacy_policy"]], READ_FREQUENCY)
        count(p5["easy_to_read"], row[col["easy_to_read"]], EASY_TO_READ)
        count(p5["privacy_policy_on_tv"], row[col["privacy_policy_on_tv"]], YES_NO_MAYBE)
        count(p5["read_privacy_policy_tv"], row[col["read_privacy_policy_tv"]], YES_NO)
        if row[col["collected_data"]]:
            p5["collected_data"].append(row[col["collected_data"]])

        # Page 6: preferences
        p6 = r["sixth"]
        count(p6["choice_matrix"], row[col["choice_matrix"]], SCALE_1_TO_5)
        if row[col["important_features"]]:
            p6["important_features"].append(row[col["important_features"]])

    # Page 7: demographics (everyone)
    p7 = r["seventh"]
    p7["ages"].append(int(row[col["age"]]))
    count(p7["gender"], row[col["gender"]], GENDER)
    p7["expertise"].append(row[col["expertise"]])


def add_export(path, layout, results):
    with open(path, encoding="utf-16", newline="") as f:
        rows = csv.reader(f, delimiter="\t")
        for _ in range(layout["skip_rows"]):
            next(rows)
        for row in rows:
            add_row(row, layout, results)


def write_results(results, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    merged = {}
    for page, data in results.items():
        merged.update(data)
        (out_dir / f"data_{page}_page_merged.json").write_text(json.dumps(data))
    (out_dir / "data_all_merged.json").write_text(json.dumps(merged))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--v1", type=Path, default=Path("data_survey_2.csv"),
                        help="export of the first survey round (default: data_survey_2.csv)")
    parser.add_argument("--v2", type=Path,
                        default=Path("data_2022/data_hbbtv-privacy_2022-11-15_15-44.csv"),
                        help="export of the 2022 survey round")
    parser.add_argument("--out-dir", type=Path, default=Path("."))
    args = parser.parse_args()

    results = empty_results()
    add_export(args.v1, LAYOUT_V1, results)
    add_export(args.v2, LAYOUT_V2, results)
    write_results(results, args.out_dir)
    print(f"Results written to {args.out_dir}/")


if __name__ == "__main__":
    main()
