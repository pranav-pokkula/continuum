# Describe a recovery decision

A reviewer can complete this worksheet in plain language. Use a made-up workload, public sample, or authorized project material. No QNX installation is needed.

1. What are the components and versions? Which component stores durable application data?
2. What single interruption can occur? List the possible histories just before recovery begins.
3. For each history, what does the decision-maker actually see? Distinguish what an experimenter can inspect afterward from what an operator could know before choosing a recovery action.
4. What must stay true throughout recovery? What must be true at the end? Give an example of a wrong answer your acceptance check would detect.
5. For each action an operator could choose, list every allowed result in each history. Describe the resulting stored data, any observation the operator receives, and whether another action is needed.
6. Which recovery steps have already been measured? Provide the source and expected behavior of each observation. Mark untested steps as unknown.
7. What additional diagnostic could distinguish histories? Could an operation change make it safe in both histories? Describe when each intervention must be installed, its prerequisites, and a nonnegative relative cost.
8. Which assumptions constrain the answer? Consider concurrent writers, retries, additional failures, and an acceptable exploration budget.

To translate the worksheet into executable model data, copy the mailbox JSON in this directory. Give each materially distinct history its own state and each measurable outcome its own check. Run the validation command in [the model guide](../docs/CHALLENGES.md). The supplied adapters only perform explicitly registered experiments.
