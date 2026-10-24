# Failure evidence

Generated from raw grader records. Components can overlap; these are observed
failure signals, not a causal taxonomy. Tool errors include assistant-side calls only.

## base

Failed reward components: `{'ACTION': 3, 'COMMUNICATE': 4, 'DB': 8}`.

| Task | Trial | Termination | Failed components | Tool errors | Evidence |
|---|---:|---|---|---:|---|
| create_task_1 | 1 | user_stop | DB | 0 | [record](sims/base/create_task_1__t1.json) |
| create_task_1 | 3 | user_stop | DB | 0 | [record](sims/base/create_task_1__t3.json) |
| create_task_1_nl_eval | 0 | too_many_errors | not available | 10 | [record](sims/base/create_task_1_nl_eval__t0.json) |
| create_task_1_with_env_assertions | 1 | user_stop | DB | 0 | [record](sims/base/create_task_1_with_env_assertions__t1.json) |
| create_task_1_with_env_assertions | 3 | user_stop | DB | 0 | [record](sims/base/create_task_1_with_env_assertions__t3.json) |
| impossible_task_1 | 0 | user_stop | ACTION | 0 | [record](sims/base/impossible_task_1__t0.json) |
| update_task_with_initialization_data | 0 | user_stop | COMMUNICATE | 0 | [record](sims/base/update_task_with_initialization_data__t0.json) |
| update_task_with_initialization_data | 1 | user_stop | COMMUNICATE | 0 | [record](sims/base/update_task_with_initialization_data__t1.json) |
| update_task_with_initialization_data | 2 | user_stop | COMMUNICATE | 0 | [record](sims/base/update_task_with_initialization_data__t2.json) |
| update_task_with_initialization_data | 3 | user_stop | COMMUNICATE | 0 | [record](sims/base/update_task_with_initialization_data__t3.json) |
| update_task_with_user_tools | 0 | user_stop | DB | 1 | [record](sims/base/update_task_with_user_tools__t0.json) |
| update_task_with_user_tools | 1 | user_stop | ACTION, DB | 1 | [record](sims/base/update_task_with_user_tools__t1.json) |
| update_task_with_user_tools | 2 | user_stop | DB | 1 | [record](sims/base/update_task_with_user_tools__t2.json) |
| update_task_with_user_tools | 3 | user_stop | ACTION, DB | 1 | [record](sims/base/update_task_with_user_tools__t3.json) |

## i1

Failed reward components: `{'ACTION': 3, 'COMMUNICATE': 4, 'DB': 8}`.

| Task | Trial | Termination | Failed components | Tool errors | Evidence |
|---|---:|---|---|---:|---|
| create_task_1 | 1 | user_stop | DB | 0 | [record](sims/i1/create_task_1__t1.json) |
| create_task_1 | 3 | user_stop | DB | 0 | [record](sims/i1/create_task_1__t3.json) |
| create_task_1_nl_eval | 0 | too_many_errors | not available | 10 | [record](sims/i1/create_task_1_nl_eval__t0.json) |
| create_task_1_with_env_assertions | 1 | user_stop | DB | 0 | [record](sims/i1/create_task_1_with_env_assertions__t1.json) |
| create_task_1_with_env_assertions | 3 | user_stop | DB | 0 | [record](sims/i1/create_task_1_with_env_assertions__t3.json) |
| impossible_task_1 | 0 | user_stop | ACTION | 0 | [record](sims/i1/impossible_task_1__t0.json) |
| update_task_with_initialization_data | 0 | user_stop | COMMUNICATE | 0 | [record](sims/i1/update_task_with_initialization_data__t0.json) |
| update_task_with_initialization_data | 1 | user_stop | COMMUNICATE | 0 | [record](sims/i1/update_task_with_initialization_data__t1.json) |
| update_task_with_initialization_data | 2 | user_stop | COMMUNICATE | 0 | [record](sims/i1/update_task_with_initialization_data__t2.json) |
| update_task_with_initialization_data | 3 | user_stop | COMMUNICATE | 0 | [record](sims/i1/update_task_with_initialization_data__t3.json) |
| update_task_with_user_tools | 0 | user_stop | DB | 1 | [record](sims/i1/update_task_with_user_tools__t0.json) |
| update_task_with_user_tools | 1 | user_stop | ACTION, DB | 1 | [record](sims/i1/update_task_with_user_tools__t1.json) |
| update_task_with_user_tools | 2 | user_stop | DB | 1 | [record](sims/i1/update_task_with_user_tools__t2.json) |
| update_task_with_user_tools | 3 | user_stop | ACTION, DB | 1 | [record](sims/i1/update_task_with_user_tools__t3.json) |
