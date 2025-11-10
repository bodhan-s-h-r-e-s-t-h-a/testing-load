"""Thread execution and management module"""
import asyncio
import time
from typing import Optional
from request_handler import make_request

async def run_thread(session, url: str, method: str,
                    query_data: Optional[dict], thread_id: int, num_requests: int):
    """Run multiple requests concurrently in a single thread"""
    thread_start = time.time()
    
    # Create all requests concurrently within this thread with request IDs
    tasks = [
        make_request(session, url, method, query_data, thread_id, request_id)
        for request_id in range(num_requests)
    ]
    results = await asyncio.gather(*tasks)
    
    thread_end = time.time()
    thread_total_time = thread_end - thread_start
    
    # Calculate thread statistics
    api_times = [r['api_response_time'] for r in results if r['api_response_time'] > 0]
    system_times = [r['total_system_time'] for r in results if r['total_system_time'] > 0]
    thread_successful = [r for r in results if r['success']]
    
    thread_stats = {
        'thread_id': thread_id,
        'total_time': thread_total_time,
        'api_response_times': api_times,
        'system_times': system_times,
        'successful': len(thread_successful),
        'failed': len(results) - len(thread_successful),
        'results': results
    }
    
    return thread_stats

