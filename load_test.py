#!/usr/bin/env python3
"""
Concurrent endpoint load testing script
Usage: python load_test.py <URL> [--concurrent N] [--requests N] [--graphql-query FILE] [--method GET|POST] [--interactive]
"""

import argparse
import asyncio
import aiohttp
import time
import json
from typing import Optional
from aiohttp import TCPConnector

# Import modules
from request_handler import make_request
from thread_manager import run_thread
from report_generator import print_hierarchical_thread_summary, print_thread_results, generate_csv_report
from console_output import print_overall_results, print_per_thread_summary
from interactive import ask_continue

async def load_test_for_query(url: str, concurrent: int, requests_per_thread: int,
                              method: str, query_data: dict, query_file_name: str,
                              interactive: bool = False):
    """Run load test for a single query file"""
    print(f"Testing {query_file_name}...", end='', flush=True)
    
    start_time = time.time()
    all_results = []
    
    # Configure connection pool for better concurrent handling
    # Increase limits to handle multiple concurrent threads
    connector = TCPConnector(
        limit=concurrent * requests_per_thread * 2,  # Allow enough connections
        limit_per_host=concurrent * requests_per_thread * 2,  # Per host limit
        ttl_dns_cache=300,  # DNS cache TTL
        use_dns_cache=True,
    )
    
    timeout = aiohttp.ClientTimeout(total=300, connect=30)  # 5 min total, 30s connect
    
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        if interactive:
            # Run threads sequentially with prompts
            for thread_id in range(concurrent):
                thread_stats = await run_thread(session, url, method, query_data, thread_id, requests_per_thread)
                all_results.append(thread_stats)
                
                # Print thread results
                print_thread_results(thread_stats)
                
                # Ask to continue
                if not ask_continue(thread_id, concurrent):
                    print(f"\nStopped by user after thread {thread_id}")
                    print(f"Remaining threads: {concurrent - thread_id - 1}")
                    break
        else:
            # Run all threads concurrently (original behavior)
            tasks = [
                run_thread(session, url, method, query_data, i, requests_per_thread)
                for i in range(concurrent)
            ]
            all_results = await asyncio.gather(*tasks)
    
    total_time = time.time() - start_time
    
    # Calculate overall statistics
    all_responses = [r for thread_stats in all_results for r in thread_stats['results']]
    successful = [r for r in all_responses if r['success']]
    failed = [r for r in all_responses if not r['success']]
    api_times = [r['api_response_time'] for r in all_responses if r['api_response_time'] > 0]
    system_times = [r['total_system_time'] for r in all_responses if r['total_system_time'] > 0]
    
    # Print simplified average results only
    print(" Done!")
    print_overall_results(query_file_name, all_responses, total_time)
    
    # Generate CSV report
    csv_path = generate_csv_report(query_file_name, all_results, all_responses, total_time)
    if csv_path:
        print(f"CSV Report: {csv_path}")
    
    return {
        'query_file': query_file_name,
        'total_requests': len(all_responses),
        'successful': len(successful),
        'failed': len(failed),
        'total_time': total_time,
        'avg_api_response_time': sum(api_times) / len(api_times) if api_times else 0,
        'avg_system_time': sum(system_times) / len(system_times) if system_times else 0,
        'min_api_response_time': min(api_times) if api_times else 0,
        'max_api_response_time': max(api_times) if api_times else 0,
        'requests_per_second': len(all_responses) / total_time if total_time > 0 else 0,
        'csv_path': csv_path
    }

async def load_test(url: str, concurrent: int, requests_per_thread: int,
                   method: str = 'GET', query_file: Optional[str] = None, 
                   interactive: bool = False):
    """Run concurrent load test - supports multiple query files"""
    # Parse query files (comma-separated)
    query_files = []
    if query_file:
        query_files = [f.strip() for f in query_file.split(',')]
    
    if not query_files:
        print("Error: No query files provided")
        return
    
    print(f"Endpoint: {url}")
    print(f"Concurrent threads: {concurrent} | Requests per thread: {requests_per_thread}")
    print(f"Query files: {len(query_files)}")
    print("---")
    
    # Load all query files
    query_data_list = []
    for qf in query_files:
        try:
            with open(qf, 'r') as f:
                query_data_list.append((qf, json.load(f)))
        except FileNotFoundError:
            print(f"Error: Query file '{qf}' not found")
            return
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON in '{qf}': {e}")
            return
    
    # Test each query file - concurrently if not interactive, sequentially if interactive
    all_query_results = []
    
    if interactive:
        # Sequential mode (for interactive prompts)
        for query_file_name, query_data in query_data_list:
            result = await load_test_for_query(
                url, concurrent, requests_per_thread, method, 
                query_data, query_file_name, interactive
            )
            all_query_results.append(result)
    else:
        # Concurrent mode - run all query files at the same time
        print(f"Running {len(query_data_list)} query file(s) concurrently...\n")
        
        tasks = [
            load_test_for_query(
                url, concurrent, requests_per_thread, method,
                query_data, query_file_name, interactive
            )
            for query_file_name, query_data in query_data_list
        ]
        all_query_results = await asyncio.gather(*tasks)
    
    # Summary comparison across all query files
    if len(all_query_results) > 1:
        print(f"\n{'='*80}")
        print("=== Summary Comparison Across All Query Files ===")
        print(f"{'='*80}")
        print(f"{'Query File':<30} {'Total Req':<12} {'Success':<10} {'Failed':<10} {'Avg API (s)':<15} {'Avg System (s)':<18} {'RPS':<12}")
        print("-" * 120)
        
        for result in all_query_results:
            print(f"{result['query_file']:<30} {result['total_requests']:<12} {result['successful']:<10} "
                  f"{result['failed']:<10} {result['avg_api_response_time']:<15.3f} {result['avg_system_time']:<18.3f} {result['requests_per_second']:<12.2f}")
        
        print("-" * 120)
        total_count = len(all_query_results)
        print(f"{'TOTAL/AVG':<30} {sum(r['total_requests'] for r in all_query_results):<12} "
              f"{sum(r['successful'] for r in all_query_results):<10} "
              f"{sum(r['failed'] for r in all_query_results):<10} "
              f"{sum(r['avg_api_response_time'] for r in all_query_results) / total_count:<15.3f} "
              f"{sum(r['avg_system_time'] for r in all_query_results) / total_count:<18.3f} "
              f"{sum(r['requests_per_second'] for r in all_query_results) / total_count:<12.2f}")

def main():
    parser = argparse.ArgumentParser(description='Concurrent endpoint load tester')
    parser.add_argument('url', help='Endpoint URL (e.g., http://abcd.com/graphql)')
    parser.add_argument('--concurrent', '-c', type=int, default=10,
                       help='Number of concurrent threads (default: 10)')
    parser.add_argument('--requests', '-r', type=int, default=100,
                       help='Number of requests per thread (default: 100)')
    parser.add_argument('--graphql-query', '-q', dest='query_file',
                       help='Path to GraphQL query JSON file(s). Multiple files can be comma-separated (e.g., file1.json,file2.json)')
    parser.add_argument('--method', '-m', default='GET', choices=['GET', 'POST'],
                       help='HTTP method (default: GET)')
    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Interactive mode: run threads one at a time and prompt after each')
    
    args = parser.parse_args()
    
    asyncio.run(load_test(
        args.url,
        args.concurrent,
        args.requests,
        args.method,
        args.query_file,
        args.interactive
    ))

if __name__ == '__main__':
    main()
