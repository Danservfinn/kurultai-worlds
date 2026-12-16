"""Hermes AIAgent turn. No external tools or session memory."""

import contextlib, sys, json, os

sys.path.insert(0, sys.argv[1])
with contextlib.redirect_stdout(sys.stderr):
    from run_agent import AIAgent

    agent = AIAgent(
        base_url=sys.argv[2] + "/v1",
        api_key="local-only",
        provider="custom",
        api_mode="chat_completions",
        model="gpt-6.3-astra",
        max_iterations=1,
        max_tokens=8192,
        quiet_mode=True,
        skip_context_files=True,
        skip_memory=True,
        skip_background_review=True,
        enabled_toolsets=[],
        cwd=os.getcwd(),
        platform="cli",
    )
    result = agent.run_conversation(
        user_message=sys.stdin.read(), system_message=sys.argv[3]
    )
print(json.dumps({"result": result.get("final_response")}))
