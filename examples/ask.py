"""Stand-in for a real model call: prompt on stdin, answer on stdout, model in the environment."""

import os
import sys

prompt = sys.stdin.read()
name = prompt.removeprefix("Say hello to ").removesuffix(".")
answer = f"Hello {name}"
print(answer.upper() if os.environ["PROMPT_REGRESSION_MODEL"] == "shout" else answer)
