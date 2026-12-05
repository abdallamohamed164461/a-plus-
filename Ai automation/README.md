# A Plus – AI Automation (n8n)

## Workflow 1: Assignment AI Evaluation (`workflow-1.json`)

### Flow
1. **Webhook (`POST /webhook/grade-assignment`)**: Receives the assignment description, reference solution, grading criteria, and student answer.
2. **Code: Prepare AI Prompt**: Builds the system & user prompts enforcing the split output format (student feedback with NO score + doctor evaluation with score, per-criterion breakdown, and rationale).
3. **HTTP: LLM Evaluation**: Calls OpenAI (`gpt-4o-mini`, `json_object` mode).
4. **Code: Parse & Sanitize Output**: Validates and clamps `suggested_score` (`0..10`) and normalizes `criteria`.
5. **Respond to Webhook**: Returns:
   ```json
   {
     "student_feedback": "نص للطالب من غير درجة",
     "suggested_score": 7.5,
     "criteria": [{"name": "…", "points": 2, "max_points": 3, "comment": "…"}],
     "doctor_rationale": "ليه الدرجة دي"
   }
   ```

### Import into n8n
1. Open n8n -> **Workflows** -> **Import from File** -> select `Ai automation/workflow-1.json`.
2. Attach your **OpenAI API** credential to the **HTTP: LLM Evaluation** node.
3. Activate the workflow.
