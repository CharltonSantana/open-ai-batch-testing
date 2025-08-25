# Product Description Rewriter using OpenAI Batch API

This Python script uses OpenAI's Batch API to rewrite product titles and descriptions to make them more compelling and engaging for potential customers.

## Features

- Processes CSV files containing product data
- Uses OpenAI's Batch API for cost-effective processing (50% discount)
- Maintains original product information while improving marketing copy
- Handles errors gracefully and provides processing status
- Supports any additional product columns (price, category, SKU, etc.)

## Setup

Dependencies will be automatically managed by uv when running the script.

## Usage

Set your OpenAI API key and run:

```bash
uv run --env OPENAI_API_KEY='your-api-key-here' product_rewriter.py <input_csv> <output_csv>
```

### Example:
```bash
uv run --env OPENAI_API_KEY='sk-your-actual-key' product_rewriter.py sample_products.csv improved_products.csv
```

Alternatively, you can set the environment variable first:
```bash
export OPENAI_API_KEY='your-api-key-here'
uv run product_rewriter.py sample_products.csv improved_products.csv
```

### Resume Interrupted Jobs

If you stop the script with Ctrl+C, you can resume later:

```bash
# Check status only
uv run --env OPENAI_API_KEY='your-key' product_rewriter.py --status batch_abc123 input.csv output.csv

# Wait for completion  
uv run --env OPENAI_API_KEY='your-key' product_rewriter.py --wait batch_abc123 input.csv output.csv
```

## CSV Format Requirements

Your input CSV must contain at minimum these columns:
- `title` - Original product title
- `description` - Original product description

Additional columns (price, category, SKU, etc.) will be preserved in the output.

## Output

The script creates a new CSV file with:
- All original columns preserved
- `improved_title` - AI-rewritten title
- `improved_description` - AI-rewritten description  
- `processing_status` - Status of each product's processing

## Processing Time

The Batch API processes requests within 24 hours. The script will:
1. Upload your requests to OpenAI
2. Poll for completion every 30 seconds
3. Download and process results when ready
4. Generate the final CSV with improved content

## Cost

Using the Batch API provides a 50% discount compared to standard API calls, making it ideal for processing large product catalogs.