"""Report generation module - CSV and console output"""
import csv
import os
from typing import Optional
from datetime import datetime
from stats_utils import percentile

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

def print_hierarchical_thread_summary(query_file_name: str, all_thread_results: list):
    """Print hierarchical thread summary with sub-threads (requests)"""
    print(f"\n{'='*80}")
    print(f"Thread Summary of {query_file_name}")
    print(f"{'='*80}")
    print(f"{'Thread':<12} {'Sub-thread':<15} {'Avg API (s)':<15} {'API Response (s)':<20} {'Status':<10}")
    print("-" * 80)
    
    # Sort threads by thread_id
    sorted_threads = sorted(all_thread_results, key=lambda x: x['thread_id'])
    
    for thread_stats in sorted_threads:
        thread_id = thread_stats['thread_id']
        api_times = thread_stats.get('api_response_times', [])
        results = thread_stats.get('results', [])
        
        # Calculate average for this thread
        avg_api = sum(api_times) / len(api_times) if api_times else 0
        
        # Print thread summary row (with average)
        print(f"{thread_id:<12} {'-':<15} {avg_api:<15.3f} {'-':<20} {'':<10}")
        
        # Print sub-threads (individual requests) under this thread
        sorted_results = sorted(results, key=lambda x: x.get('request_id', 0))
        for result in sorted_results:
            sub_thread_id = result.get('request_id', 'N/A')
            api_response = result.get('api_response_time', 0)
            status_code = result.get('status', 'N/A')
            success = result.get('success', False)
            status_text = f"✓ {status_code}" if success else f"✗ {status_code}"
            
            # Indent sub-threads with spaces
            print(f"{'':<12} {sub_thread_id:<15} {'-':<15} {api_response:<20.3f} {status_text:<10}")
        
        # Add blank line between threads
        print()

def print_thread_results(thread_stats: dict):
    """Print detailed results for a single thread"""
    thread_id = thread_stats['thread_id']
    total_thread_time = thread_stats['total_time']
    api_times = thread_stats.get('api_response_times', [])
    system_times = thread_stats.get('system_times', [])
    successful_count = thread_stats['successful']
    failed_count = thread_stats['failed']
    results = thread_stats.get('results', [])
    
    print(f"\n{'='*80}")
    print(f"--- Thread {thread_id} Detailed Results ---")
    print(f"{'='*80}")
    print(f"Thread Execution Time: {total_thread_time:.3f}s")
    print(f"Successful Requests: {successful_count}")
    print(f"Failed Requests: {failed_count}")
    
    if api_times:
        avg_api = sum(api_times) / len(api_times)
        min_api = min(api_times)
        max_api = max(api_times)
        print(f"\nAPI Response Times:")
        print(f"  Average: {avg_api:.3f}s")
        print(f"  Min: {min_api:.3f}s")
        print(f"  Max: {max_api:.3f}s")
    
    if system_times:
        avg_system = sum(system_times) / len(system_times)
        min_system = min(system_times)
        max_system = max(system_times)
        print(f"\nTotal System Times (API + Overhead):")
        print(f"  Average: {avg_system:.3f}s")
        print(f"  Min: {min_system:.3f}s")
        print(f"  Max: {max_system:.3f}s")
    
    # Print detailed per-request information
    print(f"\n--- Per-Request Details for Thread {thread_id} ---")
    print(f"{'Req ID':<8} {'Status':<8} {'API Time (s)':<15} {'Body Read (s)':<15} {'System Time (s)':<18} {'Status'}")
    print("-" * 90)
    
    for result in sorted(results, key=lambda x: x.get('request_id', 0)):
        req_id = result.get('request_id', 'N/A')
        status = result.get('status', 'N/A')
        api_time = result.get('api_response_time', 0)  # Actual server processing time
        body_time = result.get('body_read_time', 0)  # Time to read response body
        system_time = result.get('total_system_time', 0)  # Total system time
        success_text = "✓ Success" if result.get('success', False) else f"✗ {result.get('error', 'HTTP Error')[:20]}"
        
        print(f"{req_id:<8} {status:<8} {api_time:<15.3f} {body_time:<15.3f} {system_time:<18.3f} {success_text}")
    
    print(f"\nNote: API Time = Actual server processing time (request sent to headers received)")
    print(f"      Body Read Time = Time to transfer response body from server")
    print(f"      System Time = Total time including all overhead\n")

def generate_csv_report(query_file_name: str, all_thread_results: list, all_responses: list, total_time: float) -> Optional[str]:
    """Generate CSV and Excel reports organized by date and time with response content and summary statistics.
    Excel files will have frozen header rows for sticky headers."""
    try:
        # Get current date and time
        now = datetime.now()
        date_str = now.strftime("%b%d")  # e.g., "Nov04"
        time_str = now.strftime("%H_%M_%S")  # e.g., "10_27_23"
        
        # Create directory structure: report/Nov04/10_27_23/
        report_dir = os.path.join("report", date_str, time_str)
        os.makedirs(report_dir, exist_ok=True)
        
        # Extract query file name without extension
        query_base_name = os.path.splitext(os.path.basename(query_file_name))[0]
        csv_filename = f"{query_base_name}.csv"
        csv_path = os.path.join(report_dir, csv_filename)
        excel_path = None
        
        # Calculate summary statistics
        api_times = [r.get('api_response_time', 0) for r in all_responses if r.get('api_response_time', 0) > 0]
        body_read_times = [r.get('body_read_time', 0) for r in all_responses if r.get('body_read_time', 0) > 0]
        system_times = [r.get('total_system_time', 0) for r in all_responses if r.get('total_system_time', 0) > 0]
        response_sizes = [r.get('response_size', 0) for r in all_responses]
        successful = [r for r in all_responses if r.get('success', False)]
        failed = [r for r in all_responses if not r.get('success', False)]
        
        # Sort responses by thread_id and request_id (used for both CSV and Excel)
        sorted_responses = sorted(all_responses, key=lambda x: (x.get('thread_id', 0), x.get('request_id', 0)))
        
        # Write CSV file with detailed request information
        with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = [
                'Timestamp',
                'Thread_ID',
                'Request_ID',
                'HTTP_Status',
                'Success',
                'API_Response_Time_s',
                'Body_Read_Time_s',
                'Total_System_Time_s',
                'Response_Size_bytes',
                'Response_Content',
                'Error_Message',
                'Query_File'
            ]
            
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for response in sorted_responses:
                # Get response content, truncate if too long (keep first 5000 chars for CSV readability)
                response_content = response.get('response_content', '')
                if len(response_content) > 5000:
                    response_content = response_content[:5000] + "... [TRUNCATED]"
                
                # Clean response content for CSV (replace newlines and quotes)
                response_content_clean = response_content.replace('\n', ' ').replace('\r', ' ').replace('"', '""')
                
                writer.writerow({
                    'Timestamp': response.get('timestamp', datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]),
                    'Thread_ID': response.get('thread_id', 'N/A'),
                    'Request_ID': response.get('request_id', 'N/A'),
                    'HTTP_Status': response.get('status', 'N/A'),
                    'Success': 'Yes' if response.get('success', False) else 'No',
                    'API_Response_Time_s': round(response.get('api_response_time', 0), 6),
                    'Body_Read_Time_s': round(response.get('body_read_time', 0), 6),
                    'Total_System_Time_s': round(response.get('total_system_time', 0), 6),
                    'Response_Size_bytes': response.get('response_size', 0),
                    'Response_Content': response_content_clean,
                    'Error_Message': response.get('error', ''),
                    'Query_File': query_file_name
                })
            
            # Add empty row separator
            writer.writerow({})
            
            # Add Summary Statistics section
            writer.writerow({'Timestamp': 'SUMMARY STATISTICS', 'Thread_ID': '', 'Request_ID': '', 
                           'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({})
            
            # Overall statistics
            writer.writerow({'Timestamp': 'Total Requests', 'Thread_ID': len(all_responses), 
                           'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({'Timestamp': 'Successful', 'Thread_ID': len(successful), 
                           'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({'Timestamp': 'Failed', 'Thread_ID': len(failed), 
                           'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({'Timestamp': 'Success Rate %', 'Thread_ID': f"{(len(successful) / len(all_responses) * 100) if all_responses else 0:.2f}%", 
                           'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({'Timestamp': 'Total Execution Time (s)', 'Thread_ID': f"{total_time:.2f}", 
                           'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({'Timestamp': 'Requests per Second', 'Thread_ID': f"{(len(all_responses) / total_time) if total_time > 0 else 0:.2f}", 
                           'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                           'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                           'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
            writer.writerow({})
            
            # API Response Time Statistics
            if api_times:
                writer.writerow({'Timestamp': 'API RESPONSE TIME STATISTICS (s)', 'Thread_ID': '', 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Average', 'Thread_ID': f"{sum(api_times) / len(api_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Median (P50)', 'Thread_ID': f"{percentile(api_times, 50):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'P95', 'Thread_ID': f"{percentile(api_times, 95):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'P99', 'Thread_ID': f"{percentile(api_times, 99):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Min', 'Thread_ID': f"{min(api_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Max', 'Thread_ID': f"{max(api_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({})
            
            # Body Read Time Statistics
            if body_read_times:
                writer.writerow({'Timestamp': 'BODY READ TIME STATISTICS (s)', 'Thread_ID': '', 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Average', 'Thread_ID': f"{sum(body_read_times) / len(body_read_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Median (P50)', 'Thread_ID': f"{percentile(body_read_times, 50):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'P95', 'Thread_ID': f"{percentile(body_read_times, 95):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'P99', 'Thread_ID': f"{percentile(body_read_times, 99):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Min', 'Thread_ID': f"{min(body_read_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Max', 'Thread_ID': f"{max(body_read_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({})
            
            # System Time Statistics
            if system_times:
                writer.writerow({'Timestamp': 'TOTAL SYSTEM TIME STATISTICS (s)', 'Thread_ID': '', 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Average', 'Thread_ID': f"{sum(system_times) / len(system_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Median (P50)', 'Thread_ID': f"{percentile(system_times, 50):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'P95', 'Thread_ID': f"{percentile(system_times, 95):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'P99', 'Thread_ID': f"{percentile(system_times, 99):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Min', 'Thread_ID': f"{min(system_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Max', 'Thread_ID': f"{max(system_times):.6f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({})
            
            # Response Size Statistics
            if response_sizes:
                writer.writerow({'Timestamp': 'RESPONSE SIZE STATISTICS (bytes)', 'Thread_ID': '', 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Total Data Transferred', 'Thread_ID': f"{sum(response_sizes):,}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Average', 'Thread_ID': f"{sum(response_sizes) / len(response_sizes):,.0f}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Min', 'Thread_ID': f"{min(response_sizes):,}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
                writer.writerow({'Timestamp': 'Max', 'Thread_ID': f"{max(response_sizes):,}", 
                               'Request_ID': '', 'HTTP_Status': '', 'Success': '', 'API_Response_Time_s': '', 
                               'Body_Read_Time_s': '', 'Total_System_Time_s': '', 'Response_Size_bytes': '',
                               'Response_Content': '', 'Error_Message': '', 'Query_File': ''})
        
        # Generate Excel file with frozen panes (sticky headers) if openpyxl is available
        if OPENPYXL_AVAILABLE:
            excel_filename = f"{query_base_name}.xlsx"
            excel_path = os.path.join(report_dir, excel_filename)
            try:
                wb = Workbook()
                ws = wb.active
                ws.title = "Load Test Results"
                
                # Define fieldnames
                fieldnames_excel = [
                    'Timestamp', 'Thread_ID', 'Request_ID', 'HTTP_Status', 'Success',
                    'API_Response_Time_s', 'Body_Read_Time_s', 'Total_System_Time_s',
                    'Response_Size_bytes', 'Response_Content', 'Error_Message', 'Query_File'
                ]
                
                # Write header row with bold formatting
                header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
                header_font = Font(bold=True, color="FFFFFF")
                
                for col_idx, field in enumerate(fieldnames_excel, 1):
                    cell = ws.cell(row=1, column=col_idx, value=field)
                    cell.fill = header_fill
                    cell.font = header_font
                
                # Write data rows
                row_num = 2
                for response in sorted_responses:
                    response_content = response.get('response_content', '')
                    if len(response_content) > 5000:
                        response_content = response_content[:5000] + "... [TRUNCATED]"
                    
                    ws.cell(row=row_num, column=1, value=response.get('timestamp', datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]))
                    ws.cell(row=row_num, column=2, value=response.get('thread_id', 'N/A'))
                    ws.cell(row=row_num, column=3, value=response.get('request_id', 'N/A'))
                    ws.cell(row=row_num, column=4, value=response.get('status', 'N/A'))
                    ws.cell(row=row_num, column=5, value='Yes' if response.get('success', False) else 'No')
                    ws.cell(row=row_num, column=6, value=round(response.get('api_response_time', 0), 6))
                    ws.cell(row=row_num, column=7, value=round(response.get('body_read_time', 0), 6))
                    ws.cell(row=row_num, column=8, value=round(response.get('total_system_time', 0), 6))
                    ws.cell(row=row_num, column=9, value=response.get('response_size', 0))
                    ws.cell(row=row_num, column=10, value=response_content)
                    ws.cell(row=row_num, column=11, value=response.get('error', ''))
                    ws.cell(row=row_num, column=12, value=query_file_name)
                    row_num += 1
                
                # Add empty row separator
                row_num += 1
                
                # Add Summary Statistics section
                section_font = Font(bold=True, size=12)
                section_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
                
                ws.cell(row=row_num, column=1, value="SUMMARY STATISTICS").font = section_font
                ws.cell(row=row_num, column=1).fill = section_fill
                row_num += 2
                
                # Overall statistics
                stats_data = [
                    ('Total Requests', len(all_responses)),
                    ('Successful', len(successful)),
                    ('Failed', len(failed)),
                    ('Success Rate %', f"{(len(successful) / len(all_responses) * 100) if all_responses else 0:.2f}%"),
                    ('Total Execution Time (s)', f"{total_time:.2f}"),
                    ('Requests per Second', f"{(len(all_responses) / total_time) if total_time > 0 else 0:.2f}")
                ]
                
                for label, value in stats_data:
                    ws.cell(row=row_num, column=1, value=label)
                    ws.cell(row=row_num, column=2, value=value)
                    row_num += 1
                
                row_num += 1
                
                # API Response Time Statistics
                if api_times:
                    ws.cell(row=row_num, column=1, value="API RESPONSE TIME STATISTICS (s)").font = section_font
                    ws.cell(row=row_num, column=1).fill = section_fill
                    row_num += 1
                    
                    api_stats = [
                        ('Average', f"{sum(api_times) / len(api_times):.6f}"),
                        ('Median (P50)', f"{percentile(api_times, 50):.6f}"),
                        ('P95', f"{percentile(api_times, 95):.6f}"),
                        ('P99', f"{percentile(api_times, 99):.6f}"),
                        ('Min', f"{min(api_times):.6f}"),
                        ('Max', f"{max(api_times):.6f}")
                    ]
                    
                    for label, value in api_stats:
                        ws.cell(row=row_num, column=1, value=label)
                        ws.cell(row=row_num, column=2, value=value)
                        row_num += 1
                    
                    row_num += 1
                
                # Body Read Time Statistics
                if body_read_times:
                    ws.cell(row=row_num, column=1, value="BODY READ TIME STATISTICS (s)").font = section_font
                    ws.cell(row=row_num, column=1).fill = section_fill
                    row_num += 1
                    
                    body_stats = [
                        ('Average', f"{sum(body_read_times) / len(body_read_times):.6f}"),
                        ('Median (P50)', f"{percentile(body_read_times, 50):.6f}"),
                        ('P95', f"{percentile(body_read_times, 95):.6f}"),
                        ('P99', f"{percentile(body_read_times, 99):.6f}"),
                        ('Min', f"{min(body_read_times):.6f}"),
                        ('Max', f"{max(body_read_times):.6f}")
                    ]
                    
                    for label, value in body_stats:
                        ws.cell(row=row_num, column=1, value=label)
                        ws.cell(row=row_num, column=2, value=value)
                        row_num += 1
                    
                    row_num += 1
                
                # System Time Statistics
                if system_times:
                    ws.cell(row=row_num, column=1, value="TOTAL SYSTEM TIME STATISTICS (s)").font = section_font
                    ws.cell(row=row_num, column=1).fill = section_fill
                    row_num += 1
                    
                    system_stats = [
                        ('Average', f"{sum(system_times) / len(system_times):.6f}"),
                        ('Median (P50)', f"{percentile(system_times, 50):.6f}"),
                        ('P95', f"{percentile(system_times, 95):.6f}"),
                        ('P99', f"{percentile(system_times, 99):.6f}"),
                        ('Min', f"{min(system_times):.6f}"),
                        ('Max', f"{max(system_times):.6f}")
                    ]
                    
                    for label, value in system_stats:
                        ws.cell(row=row_num, column=1, value=label)
                        ws.cell(row=row_num, column=2, value=value)
                        row_num += 1
                    
                    row_num += 1
                
                # Response Size Statistics
                if response_sizes:
                    ws.cell(row=row_num, column=1, value="RESPONSE SIZE STATISTICS (bytes)").font = section_font
                    ws.cell(row=row_num, column=1).fill = section_fill
                    row_num += 1
                    
                    size_stats = [
                        ('Total Data Transferred', f"{sum(response_sizes):,}"),
                        ('Average', f"{sum(response_sizes) / len(response_sizes):,.0f}"),
                        ('Min', f"{min(response_sizes):,}"),
                        ('Max', f"{max(response_sizes):,}")
                    ]
                    
                    for label, value in size_stats:
                        ws.cell(row=row_num, column=1, value=label)
                        ws.cell(row=row_num, column=2, value=value)
                        row_num += 1
                
                # Freeze the first row (header) for sticky headers
                ws.freeze_panes = 'A2'
                
                # Auto-adjust column widths
                for col in range(1, len(fieldnames_excel) + 1):
                    column_letter = get_column_letter(col)
                    max_length = 0
                    for row in ws[column_letter]:
                        try:
                            if len(str(row.value)) > max_length:
                                max_length = len(str(row.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
                    ws.column_dimensions[column_letter].width = adjusted_width
                
                wb.save(excel_path)
                print(f"Excel Report (with sticky headers): {excel_path}")
            except Exception as e:
                print(f"Warning: Could not generate Excel file: {e}")
                excel_path = None
        else:
            print(f"Note: Install 'openpyxl' (pip install openpyxl) to generate Excel files with sticky headers")
        
        return csv_path
        
    except Exception as e:
        print(f"Error generating CSV report: {e}")
        return None

