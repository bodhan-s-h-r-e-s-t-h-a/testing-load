"""Console output formatting module"""
from stats_utils import percentile

def print_overall_results(query_file_name: str, all_responses: list, total_time: float):
    """Print simplified average statistics for each JSON file"""
    successful = [r for r in all_responses if r['success']]
    failed = [r for r in all_responses if not r['success']]
    api_times = [r['api_response_time'] for r in all_responses if r['api_response_time'] > 0]
    system_times = [r['total_system_time'] for r in all_responses if r['total_system_time'] > 0]
    response_sizes = [r.get('response_size', 0) for r in all_responses]
    
    # Calculate averages
    avg_api_time = sum(api_times) / len(api_times) if api_times else 0
    avg_system_time = sum(system_times) / len(system_times) if system_times else 0
    avg_response_size = sum(response_sizes) / len(response_sizes) if response_sizes else 0
    success_rate = (len(successful) / len(all_responses) * 100) if all_responses else 0
    rps = (len(all_responses) / total_time) if total_time > 0 else 0
    
    # Print simplified summary
    print(f"\n{'='*80}")
    print(f"=== Average Results for {query_file_name} ===")
    print(f"{'='*80}")
    print(f"Total Requests: {len(all_responses):,}")
    print(f"Success Rate: {success_rate:.2f}% ({len(successful):,} successful, {len(failed):,} failed)")
    print(f"Average API Response Time: {avg_api_time:.3f}s ({avg_api_time * 1000:.3f}ms)")
    print(f"Average System Time: {avg_system_time:.3f}s ({avg_system_time * 1000:.3f}ms)")
    print(f"Average Response Size: {avg_response_size:,.0f} bytes ({avg_response_size / 1024:.2f} KB)")
    print(f"Requests per Second (RPS): {rps:.2f}")
    print(f"Total Execution Time: {total_time:.2f}s")

def print_per_thread_summary(query_file_name: str, all_results: list):
    """Print per-thread statistics summary"""
    from stats_utils import percentile
    
    print(f"\n{'='*80}")
    print(f"=== Per-Thread Statistics Summary for {query_file_name} ===")
    print(f"{'='*80}")
    print(f"{'Thread':<8} {'Total Time':<12} {'Avg API':<12} {'P95 API':<12} {'Max API':<12} {'Success':<8} {'Failed':<8} {'Success %':<10}")
    print("-" * 100)
    
    for thread_stats in sorted(all_results, key=lambda x: x['thread_id']):
        thread_id = thread_stats['thread_id']
        total_thread_time = thread_stats['total_time']
        api_times_thread = thread_stats.get('api_response_times', [])
        successful_count = thread_stats['successful']
        failed_count = thread_stats['failed']
        total_requests = successful_count + failed_count
        
        if api_times_thread:
            avg_api = sum(api_times_thread) / len(api_times_thread)
            p95_api = percentile(api_times_thread, 95)
            max_api = max(api_times_thread)
            success_rate = (successful_count / total_requests * 100) if total_requests > 0 else 0
            print(f"{thread_id:<8} {total_thread_time:<12.3f} {avg_api:<12.3f} {p95_api:<12.3f} {max_api:<12.3f} {successful_count:<8} {failed_count:<8} {success_rate:<10.1f}%")
        else:
            success_rate = (successful_count / total_requests * 100) if total_requests > 0 else 0
            print(f"{thread_id:<8} {total_thread_time:<12.3f} {'N/A':<12} {'N/A':<12} {'N/A':<12} {successful_count:<8} {failed_count:<8} {success_rate:<10.1f}%")
    
    # Thread performance comparison
    if len(all_results) > 1:
        thread_avg_times = []
        for thread_stats in all_results:
            api_times_thread = thread_stats.get('api_response_times', [])
            if api_times_thread:
                thread_avg_times.append((thread_stats['thread_id'], sum(api_times_thread) / len(api_times_thread)))
        
        if thread_avg_times:
            thread_avg_times.sort(key=lambda x: x[1])
            fastest_thread = thread_avg_times[0]
            slowest_thread = thread_avg_times[-1]
            
            print(f"\n--- Thread Performance Comparison ---")
            print(f"Fastest Thread: Thread {fastest_thread[0]} (Avg: {fastest_thread[1]:.3f}s)")
            print(f"Slowest Thread: Thread {slowest_thread[0]} (Avg: {slowest_thread[1]:.3f}s)")
            if len(thread_avg_times) > 1:
                performance_diff = ((slowest_thread[1] - fastest_thread[1]) / fastest_thread[1]) * 100
                print(f"Performance Difference: {performance_diff:.1f}% slower")

