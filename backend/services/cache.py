from cachetools import TTLCache
import time

# Cache to store query results keyed by session_id + query
# TTL 1 hour
query_cache = TTLCache(maxsize=1000, ttl=3600)

def get_cached_response(session_id: str, query: str):
    key = f"{session_id}:{query}"
    return query_cache.get(key)

def set_cached_response(session_id: str, query: str, state: dict):
    key = f"{session_id}:{query}"
    query_cache[key] = state

def get_user_sessions(user_id: str):
    """
    Fetch all cached sessions for a given user.
    In a real system, this would query the DB. We'll query query_log.db for full_state.
    """
    from services.query_log import _get_conn
    import json
    
    conn = _get_conn()
    rows = conn.execute(
        "SELECT session_id, full_state FROM query_log WHERE user_id = ? ORDER BY id DESC",
        (user_id,)
    ).fetchall()
    
    sessions = []
    seen = set()
    for r in rows:
        sid = r["session_id"]
        if sid not in seen:
            seen.add(sid)
            try:
                state = json.loads(r["full_state"])
                sessions.append(state)
            except:
                pass
    return sessions
