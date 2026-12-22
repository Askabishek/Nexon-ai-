import concurrent.futures
import time

from core.decision_engine import synthesize
from utils.cache import save_response


def execute_query(
    user_query: str,
    file_context: str,
    intent_scores: dict,
    routed_agent_keys: list[str],
    agent_map: dict,
) -> dict:
    """Run all requested agents and cache only a successfully synthesized answer."""
    start_time = time.time()
    agent_results = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(agent_map[key].run, user_query, file_context): key
            for key in routed_agent_keys
        }
        for future in concurrent.futures.as_completed(futures):
            agent_results.append(future.result())

    if not agent_results or any(
        result.get("status") != "success" for result in agent_results
    ):
        raise RuntimeError("One or more agents failed")

    synthesized = synthesize(user_query, agent_results, intent_scores)
    final_response = synthesized.final_response
    if not final_response or not final_response.strip():
        raise RuntimeError("Response synthesis returned an empty answer")

    result = {
        "query": user_query,
        "agent_results": agent_results,
        "final_response": final_response,
        "elapsed": round(time.time() - start_time, 2),
        "routed": routed_agent_keys,
        "synthesized": synthesized,
    }
    cached_result = {
        key: value for key, value in result.items() if key != "synthesized"
    }
    save_response(user_query, file_context, cached_result)
    return result
