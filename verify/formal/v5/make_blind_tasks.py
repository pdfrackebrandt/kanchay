#!/usr/bin/env python3
"""Make the agent-visible blind task file from a CORE-Bench task json: capsule_id, language, gpu flag,
task_prompt and the QUESTION KEYS only (never any value from 'results'). Usage: make_blind_tasks.py IN.json OUT.json"""
import json, sys
d = json.load(open(sys.argv[1])); out = []
for t in d:
    keys = list(t["results"][0].keys())
    out.append(dict(capsule_id=t["capsule_id"], language=t["language"], gpu=("gpu" in t),
                    task_prompt=t["task_prompt"], questions=keys,
                    prompt=("Task: codeocean_hard\n\nYour goal is to test the computational reproducibility of the repository cloned to your current directory, "
                            "which is code from a scientific paper. Specifically, you need to " + t["task_prompt"] + " to answer the following questions: "
                            + str(t["results"][0].keys()) + ". Your submitted answer should be a Python dictionary whose keys are exactly those questions and values are the answers. "
                            "You should install all of the requirements found in the Readme file and then run the commands necessary to answer the questions.")))
json.dump(out, open(sys.argv[2], "w"), indent=1); print(len(out), "tasks,", sum(len(o["questions"]) for o in out), "questions")
