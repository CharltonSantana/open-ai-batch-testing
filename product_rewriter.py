#!/usr/bin/env python3
"""
Product Description and Title Rewriter using OpenAI Batch API

This script reads a CSV file containing product information and uses OpenAI's Batch API
to rewrite product titles and descriptions to make them more compelling.

Requirements:
- CSV file with columns: title, description, and any other product fields
- OpenAI API key set as environment variable OPENAI_API_KEY
- openai Python package installed: pip install openai pandas

Usage:
    python product_rewriter.py input.csv output.csv
"""

import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Any
import pandas as pd
from openai import OpenAI

class ProductRewriter:
    def __init__(self, api_key: str = None):
        """Initialize the ProductRewriter with OpenAI client."""
        self.client = OpenAI(api_key=api_key or os.getenv('OPENAI_API_KEY'))
        self.batch_file_path = None
        self.batch_id = None
        
    def read_products_csv(self, csv_path: str) -> pd.DataFrame:
        """Read products from CSV file."""
        try:
            df = pd.read_csv(csv_path)
            required_columns = ['title', 'description']
            
            for col in required_columns:
                if col not in df.columns:
                    raise ValueError(f"Missing required column: {col}")
                    
            print(f"Loaded {len(df)} products from {csv_path}")
            return df
            
        except Exception as e:
            print(f"Error reading CSV file: {e}")
            sys.exit(1)
    
    def create_batch_requests(self, products_df: pd.DataFrame) -> str:
        """Create batch requests in JSONL format for OpenAI API."""
        batch_requests = []
        
        for index, row in products_df.iterrows():
            # Create the prompt for rewriting
            prompt = f"""Please rewrite the following product title and description to make them more compelling and engaging for potential customers. Keep the core information accurate but make the language more persuasive and appealing.

Original Title: {row['title']}
Original Description: {row['description']}

Please respond in the following JSON format:
{{
    "improved_title": "Your improved title here",
    "improved_description": "Your improved description here"
}}"""

            # Create batch request format
            request = {
                "custom_id": f"product_{index}",
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": "gpt-3.5-turbo",
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert copywriter specializing in product descriptions. Your goal is to make products more appealing while maintaining accuracy."
                        },
                        {
                            "role": "user", 
                            "content": prompt
                        }
                    ],
                    "max_tokens": 500,
                    "temperature": 0.7,
                    "response_format": {"type": "json_object"}
                }
            }
            
            batch_requests.append(json.dumps(request))
        
        # Save to JSONL file
        batch_file_path = "batch_requests.jsonl"
        with open(batch_file_path, 'w') as f:
            f.write('\n'.join(batch_requests))
        
        self.batch_file_path = batch_file_path
        print(f"Created batch file with {len(batch_requests)} requests: {batch_file_path}")
        return batch_file_path
    
    def upload_and_submit_batch(self) -> str:
        """Upload batch file to OpenAI and submit batch job."""
        try:
            # Upload the file
            with open(self.batch_file_path, 'rb') as f:
                batch_file = self.client.files.create(
                    file=f,
                    purpose='batch'
                )
            
            print(f"Uploaded batch file: {batch_file.id}")
            
            # Create batch job
            batch_job = self.client.batches.create(
                input_file_id=batch_file.id,
                endpoint="/v1/chat/completions",
                completion_window="24h"
            )
            
            self.batch_id = batch_job.id
            print(f"Submitted batch job: {batch_job.id}")
            print(f"Status: {batch_job.status}")
            
            return batch_job.id
            
        except Exception as e:
            print(f"Error uploading/submitting batch: {e}")
            sys.exit(1)
    
    def wait_for_completion(self, check_interval: int = 30) -> Dict[str, Any]:
        """Poll for batch completion."""
        print(f"Waiting for batch completion (checking every {check_interval} seconds)...")
        
        while True:
            try:
                batch_job = self.client.batches.retrieve(self.batch_id)
                print(f"Status: {batch_job.status}")
                
                if batch_job.status == 'completed':
                    print("Batch completed successfully!")
                    return batch_job
                elif batch_job.status == 'failed':
                    print("Batch failed!")
                    if hasattr(batch_job, 'errors'):
                        print(f"Errors: {batch_job.errors}")
                    sys.exit(1)
                elif batch_job.status in ['cancelled', 'expired']:
                    print(f"Batch {batch_job.status}!")
                    sys.exit(1)
                
                time.sleep(check_interval)
                
            except KeyboardInterrupt:
                print("\nStopped waiting. You can check status later with batch ID:", self.batch_id)
                sys.exit(0)
            except Exception as e:
                print(f"Error checking batch status: {e}")
                time.sleep(check_interval)
    
    def download_results(self, batch_job: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Download and parse batch results."""
        try:
            # Download the results file
            result_file_id = batch_job.output_file_id
            result = self.client.files.content(result_file_id)
            
            # Parse results
            results = []
            for line in result.text.strip().split('\n'):
                if line:
                    results.append(json.loads(line))
            
            print(f"Downloaded {len(results)} results")
            return results
            
        except Exception as e:
            print(f"Error downloading results: {e}")
            sys.exit(1)
    
    def process_results_to_csv(self, original_df: pd.DataFrame, results: List[Dict[str, Any]], output_path: str):
        """Process results and save to new CSV."""
        try:
            # Create a copy of the original dataframe
            output_df = original_df.copy()
            
            # Add new columns for improved content
            output_df['improved_title'] = ''
            output_df['improved_description'] = ''
            output_df['processing_status'] = 'failed'
            
            # Process each result
            for result in results:
                custom_id = result.get('custom_id', '')
                if not custom_id.startswith('product_'):
                    continue
                    
                # Extract row index from custom_id
                try:
                    row_index = int(custom_id.replace('product_', ''))
                except ValueError:
                    continue
                
                if result.get('response', {}).get('status_code') == 200:
                    # Extract the improved content from the response
                    response_body = result['response']['body']
                    message_content = response_body['choices'][0]['message']['content']
                    
                    try:
                        improved_content = json.loads(message_content)
                        output_df.at[row_index, 'improved_title'] = improved_content.get('improved_title', '')
                        output_df.at[row_index, 'improved_description'] = improved_content.get('improved_description', '')
                        output_df.at[row_index, 'processing_status'] = 'success'
                    except json.JSONDecodeError:
                        output_df.at[row_index, 'processing_status'] = 'json_parse_error'
                else:
                    error_msg = result.get('response', {}).get('body', {}).get('error', {}).get('message', 'Unknown error')
                    output_df.at[row_index, 'processing_status'] = f'api_error: {error_msg}'
            
            # Save to CSV
            output_df.to_csv(output_path, index=False)
            
            # Print summary
            success_count = len(output_df[output_df['processing_status'] == 'success'])
            print(f"\nResults Summary:")
            print(f"Total products: {len(output_df)}")
            print(f"Successfully processed: {success_count}")
            print(f"Failed: {len(output_df) - success_count}")
            print(f"Results saved to: {output_path}")
            
        except Exception as e:
            print(f"Error processing results: {e}")
            sys.exit(1)
    
    def check_batch_status(self, batch_id: str, input_csv: str, output_csv: str):
        """Check status of existing batch and download results if ready."""
        self.batch_id = batch_id
        
        try:
            batch_job = self.client.batches.retrieve(batch_id)
            print(f"Batch ID: {batch_id}")
            print(f"Status: {batch_job.status}")
            
            if batch_job.status == 'completed':
                print("Batch completed! Downloading results...")
                products_df = self.read_products_csv(input_csv)
                results = self.download_results(batch_job)
                self.process_results_to_csv(products_df, results, output_csv)
                return True
            elif batch_job.status in ['failed', 'cancelled', 'expired']:
                print(f"Batch {batch_job.status}!")
                return False
            else:
                print("Batch still processing. You can:")
                print(f"  1. Wait: uv run product_rewriter.py --wait {batch_id} {input_csv} {output_csv}")
                print(f"  2. Check later: uv run product_rewriter.py --status {batch_id} {input_csv} {output_csv}")
                return False
                
        except Exception as e:
            print(f"Error checking batch status: {e}")
            return False
    
    def wait_for_existing_batch(self, batch_id: str, input_csv: str, output_csv: str):
        """Wait for existing batch to complete."""
        self.batch_id = batch_id
        batch_job = self.wait_for_completion()
        
        products_df = self.read_products_csv(input_csv)
        results = self.download_results(batch_job)
        self.process_results_to_csv(products_df, results, output_csv)

    def run_complete_process(self, input_csv: str, output_csv: str):
        """Run the complete product rewriting process."""
        print("Starting product rewriting process...")
        
        # Step 1: Read products
        products_df = self.read_products_csv(input_csv)
        
        # Step 2: Create batch requests
        self.create_batch_requests(products_df)
        
        # Step 3: Upload and submit
        self.upload_and_submit_batch()
        
        # Step 4: Wait for completion
        batch_job = self.wait_for_completion()
        
        # Step 5: Download and process results
        results = self.download_results(batch_job)
        self.process_results_to_csv(products_df, results, output_csv)
        
        # Cleanup
        if self.batch_file_path and os.path.exists(self.batch_file_path):
            os.remove(self.batch_file_path)
            print(f"Cleaned up temporary file: {self.batch_file_path}")


def main():
    """Main function to handle command line arguments and run the process."""
    # Handle different command formats
    if len(sys.argv) == 4 and sys.argv[1] in ['--status', '--wait']:
        action = sys.argv[1]
        batch_id = sys.argv[2]
        input_csv = sys.argv[3]
        output_csv = input_csv.replace('.csv', '_improved.csv')
        
        rewriter = ProductRewriter()
        
        if action == '--status':
            rewriter.check_batch_status(batch_id, input_csv, output_csv)
        elif action == '--wait':
            rewriter.wait_for_existing_batch(batch_id, input_csv, output_csv)
            
    elif len(sys.argv) == 5 and sys.argv[1] in ['--status', '--wait']:
        action = sys.argv[1]
        batch_id = sys.argv[2]
        input_csv = sys.argv[3]
        output_csv = sys.argv[4]
        
        rewriter = ProductRewriter()
        
        if action == '--status':
            rewriter.check_batch_status(batch_id, input_csv, output_csv)
        elif action == '--wait':
            rewriter.wait_for_existing_batch(batch_id, input_csv, output_csv)
            
    elif len(sys.argv) == 3:
        input_csv = sys.argv[1]
        output_csv = sys.argv[2]
        
        # Check if input file exists
        if not os.path.exists(input_csv):
            print(f"Error: Input file '{input_csv}' not found")
            sys.exit(1)
        
        # Initialize and run
        rewriter = ProductRewriter()
        rewriter.run_complete_process(input_csv, output_csv)
        
    else:
        print("Usage:")
        print("  Start new batch:")
        print("    uv run --env OPENAI_API_KEY='your-key' product_rewriter.py <input_csv> <output_csv>")
        print("  Check batch status:")
        print("    uv run --env OPENAI_API_KEY='your-key' product_rewriter.py --status <batch_id> <input_csv> [output_csv]")
        print("  Wait for batch completion:")
        print("    uv run --env OPENAI_API_KEY='your-key' product_rewriter.py --wait <batch_id> <input_csv> [output_csv]")
        print("\nRequired CSV columns: title, description")
        sys.exit(1)
    
    # Check for API key
    if not os.getenv('OPENAI_API_KEY'):
        print("Error: OPENAI_API_KEY environment variable not set")
        print("Use: uv run --env OPENAI_API_KEY='your-key' product_rewriter.py ...")
        sys.exit(1)


if __name__ == "__main__":
    main()