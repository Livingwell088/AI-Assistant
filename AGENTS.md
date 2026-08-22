# AGENTS.md

## Project
Ming House AI Assistant

Customer-facing RAG assistant for Ming House restaurant.

## Current goal
Finalize retrieval, complete critical regression testing, and deploy a stable production version.

Do not make large architectural refactors unless explicitly requested.
Prefer targeted fixes with regression tests.

## Stack
- Python 3.12
- OpenAI API
- ChromaDB
- Docker for persistent Chroma
- pandas
- pytest
- uv
- LangChain packages are installed, but the current assistant does not require LangGraph.

## Important directories
- `backend/src/ming_house_ai/` — application code
- `backend/tests/` — tests
- `backend/data/menu/` — menu CSV/JSON data

## Core retrieval flow

Customer question
→ validation
→ follow-up detection
→ route menu/info/both
→ menu constraint extraction
→ determine whether current query refines previous menu request
→ apply persistent menu preferences
→ build retrieval query
→ Chroma retrieval
→ deterministic menu filtering
→ business rules
→ score/context filtering
→ LLM answer generation
→ conversation state update

## Conversation state

`MingHouseAssistant` currently maintains:
- `history`
- `active_menu_subject`
- `active_menu_item`
- `active_info_topic`
- `active_menu_constraints`
- `persistent_menu_preferences`

Do not assume these can be shared across users in production.
Each customer session must have isolated conversation state.

## Menu constraints

Current constraint model includes concepts such as:
- category
- group_type
- protein
- spicy
- exclude
- persistent_exclude
- min_price
- max_price
- size
- option
- menu_number
- dish_name
- similar_to

## Constraint lifetime rules

Temporary constraints apply only to the current search/refinement chain.

Example:
- "No lunch specials" → temporary exclusion

Persistent exclusions represent longer-lived customer preferences.

Examples:
- "I don't eat beef" → persistent exclusion
- "I avoid pork" → persistent exclusion

An explicit positive request can override a matching persistent exclusion.

Example:
- User: "I don't eat beef."
- Later: "Show me something with beef."
- The new explicit beef request should remove/override the old beef exclusion.

## Protein rules

Protein metadata comes from the menu source data.

Examples:
- Shrimp w. Broccoli → shrimp
- Pepper Steak w. Onion → beef
- Triple Delight → beef | chicken | shrimp

Do not infer protein only from the dish name if metadata exists.

Mixed selectable variants should remain when at least one valid option survives.

Example:
L26 Hot & Spicy Chicken or Beef
- no beef → retain Chicken option only

A fixed dish containing multiple proteins is not the same as selectable variants.

Example:
Triple Delight with beef/chicken/shrimp
- no beef → remove the dish

## Lunch Special business rule

Lunch Specials are available only until 3:00 PM local Ming House time.

Timezone:
`America/New_York`

Normal recommendations at or after 3:00 PM must not recommend Lunch Specials.

Explicit questions about Lunch Specials or a specific Lunch Special may still retrieve them, but the answer should explain that they are currently unavailable.

Time availability should be enforced deterministically in Python, not left only to the LLM.

## Retrieval behavior to preserve

Important working behavior includes:
- exact menu number lookup
- dish-name lookup
- pint/quart follow-ups
- protein filtering
- spicy filtering
- price constraints
- category/group filtering
- similar-dish retrieval
- active menu subject/item follow-ups
- restaurant information follow-ups
- persistent dietary exclusions
- variant-aware exclusions

Do not regress these while fixing another feature.

## Known deferred issues

Do not prioritize these before launch unless they break a critical flow:
- "cheap" / cheapest ranking
- largest portion
- best value
- perfect seafood umbrella handling
- advanced ingredient exclusions
- minor answer formatting
- minor ranking improvements

## Test philosophy

When fixing a bug:
1. Reproduce it.
2. Identify the root cause.
3. Add or update a regression test.
4. Make the smallest reasonable fix.
5. Run the relevant focused tests.
6. Run the critical regression suite before declaring the task complete.

Do not patch individual prompts unless the bug truly belongs in prompting.

## Commands

Run from `backend/` unless noted otherwise.

Main CLI:
`uv run python -m ming_house_ai.main`

Tests:
`uv run pytest`

If there are narrower test commands in the repo, prefer those first and then run the broader suite.

## Coding guidelines
- Preserve current behavior unless the task explicitly changes it.
- Prefer deterministic filtering/business rules over asking the LLM to enforce hard constraints.
- Do not hardcode individual dish-name exceptions when the data model can represent the rule.
- Avoid large refactors immediately before deployment.
- Do not expose secrets or commit `.env`.
- Report tests run and any remaining failures.