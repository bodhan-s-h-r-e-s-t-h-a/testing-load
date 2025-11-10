"""HTTP request handling module"""
import aiohttp
import time
from typing import Optional
from datetime import datetime

async def make_request(session: aiohttp.ClientSession, url: str, method: str, 
                      query_data: Optional[dict] = None, thread_id: int = 0, 
                      request_id: int = 0):
    """Make a single HTTP request with detailed timing
    
    The actual API response time is measured from when the request is sent
    to when the response headers are received (server processing time).
    """
    system_start = time.time()
    
    try:
        if method.upper() == 'POST':
            # Start timing before making the request
            request_sent_time = time.time()
            
            # async with session.post() establishes connection, sends request, and waits for headers
            # When we enter this context, the request is sent and we're waiting for response
            async with session.post(url, json=query_data) as response:
                # When we get here, response headers are received
                # This is the ACTUAL API response time (server processing time)
                headers_received_time = time.time()
                actual_api_response_time = headers_received_time - request_sent_time
                
                # Read response body (this is just network transfer, not server processing)
                response_text = await response.text()
                response_body_complete = time.time()
                body_read_time = response_body_complete - headers_received_time
                
            system_end = time.time()
            total_system_time = system_end - system_start
            
            return {
                'request_id': request_id,
                'thread_id': thread_id,
                'status': response.status,
                'api_response_time': actual_api_response_time,  # Actual server processing time
                'body_read_time': body_read_time,  # Time to read response body
                'total_system_time': total_system_time,  # Total including all overhead
                'success': response.status < 400,
                'response_size': len(response_text) if response_text else 0,
                'response_content': response_text,  # Store full response content
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            }
        else:
            request_sent_time = time.time()
            
            async with session.get(url) as response:
                headers_received_time = time.time()
                actual_api_response_time = headers_received_time - request_sent_time
                
                response_text = await response.text()
                response_body_complete = time.time()
                body_read_time = response_body_complete - headers_received_time
                
            system_end = time.time()
            total_system_time = system_end - system_start
            
            return {
                'request_id': request_id,
                'thread_id': thread_id,
                'status': response.status,
                'api_response_time': actual_api_response_time,  # Actual server processing time
                'body_read_time': body_read_time,  # Time to read response body
                'total_system_time': total_system_time,  # Total including all overhead
                'success': response.status < 400,
                'response_size': len(response_text) if response_text else 0,
                'response_content': response_text,  # Store full response content
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            }
    except Exception as e:
        system_end = time.time()
        total_system_time = system_end - system_start
        return {
            'request_id': request_id,
            'thread_id': thread_id,
            'status': 0,
            'api_response_time': 0,
            'body_read_time': 0,
            'total_system_time': total_system_time,
            'success': False,
            'error': str(e),
            'response_size': 0,
            'response_content': '',  # No response content for errors
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        }

