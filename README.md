# NYU AI-Zoning Project

The Advent of Large Language Models (LLMs) has transformed many facets of society, enabling groundbreaking applications across diverse fields. This project aims to leverage LLMs to analyze and study the zoning landscape in the United States. This current repository offers a demo model that is tested with zoning ordinances extracted from Wheaton, Illinois. 

For the latest paper please see [here](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4627587). 

For the latest data please see [here](https://www.dropbox.com/scl/fo/7ujwxl4fbzor65vu7zjku/ABezF48kL_THI_nfA35PIGQ?rlkey=0aip2l0c0hq2dvplou040hqhu&st=99ow05cq&dl=0). 

All are included in the repository besides the .env file, which you will need to create in the main AI-Zoning directory (same directory as config.yaml). A guide on what to include in you .env file, as well as documentation for all the key components of the repository, can be found in the readme folder of this repository.  

The code in this repository was containerized using Docker. To demo the code, please refer to the following guide on running containerized code: https://drive.google.com/file/d/1BiEs74T4dKHhyQI2Je3EUJxNfzEcvsD0/view?usp=sharing

# AI and Zoning: Using Large Language Models for Regulatory Analysis

This repository is dedicated to the use of Large Language Models (LLMs) for parsing zoning documents. We introduce a generative regulatory measurement approach to decode and interpret statutes and administrative documents. This project leverages LLMs to construct a detailed assessment of U.S. zoning regulations and examines the correlation between these regulations, housing costs, and construction. 

The work demonstrates the reliability of LLMs in analyzing complex regulatory datasets.

For the latest paper, please see [here](https://static1.squarespace.com/static/56086d00e4b0fb7874bc2d42/t/653b143abbdc5f5bfacf947a/1698370623319/AI_Zoning.pdf).

## Table of Contents
1. [Setup](#setup)
2. [Overview](#overview)
3. [Code Structure](#code-structure)
4. [Data Structure](#data-structure)
5. [Results](#results)
6. [Contact and License](#contact-and-license)

## Setup

### Main Dependencies
To install the Python packages required for this project, please run the following command in your terminal:

```bash
pip install -r requirements.txt
```

## Overview

The project is divided into several key components:

1. **Embeddings Setup:** This process creates embeddings from raw text and stores them in the defined path.
2. **LLM Inference:** We use OpenAI models (e.g., GPT-3.5, GPT-4) to process zoning questions and generate structured answers.
3. **Data Preprocessing:** This includes downloading shape files, merging raw housing/demographic data, and preparing municipality identifier datasets.
4. **Main Model Code:** The core processing logic handles question-municipality pairs, organizes the data flow, and runs the model using parallel processing.

### For a visual overview of the embedding and inference processes, see the diagrams linked below:
- Embeddings Workflow
- Inference Workflow

## Code Structure

The codebase is organized into several key folders and files:

1. **Raw Data**  
   - Contains the raw zoning and housing-related data necessary for analysis.
   
2. **Processed Data**  
   - Stores the output from embedding processes, LLM inferences, and additional processed datasets.
   
3. **Code**  
   - Split into the following sections:
     - **Pre-Processing Code:** Prepares raw datasets for analysis, including downloading shape files and merging data.
     - **Main Model Code:** Runs the core model logic, including LLM inference and embeddings.
     - **Tables and Figures Code:** Generates the tables and figures used for analysis and reporting.

### Key Files:

- [Configuration Setup](readme/config.md): Defines paths and settings required for the embedding and LLM processes, including API keys and paths to data directories.
- [Context Building Code](readme/context_building.md): Builds the context needed to process and answer zoning-related questions.
- [Embedding Code](readme/embedding.md): Manages embedding processes, ensuring raw text is split into manageable sections.
- [GPT Functions](readme/gpt_functions.md): Helper functions for interacting with OpenAI's API, including token counting and batching logic.
- [Helper Functions](readme/helper_functions.md): Utility functions for data management and error handling.
- [Question-Answer Code](readme/qa_code.md): Core logic for processing question-municipality pairs and managing LLM inferences.
- [Question-Municipality Pairing](readme/question_muni_pair.md): Manages the lifecycle of question-municipality pairs, including initialization and embedding.
- [Model Batch Process](readme/model_batch.md): Batch processing logic for SLURM job arrays, allowing for distributed computing across nodes.

## Data Structure

### Raw Data

The `raw_data` folder contains several essential datasets:

- **Sample Data.xlsx:** List of municipalities and their zoning ordinances.
- **Questions.xlsx:** List of questions used in the analysis, including binary and numerical categories.

### Processed Data

Processed data includes:

- **Embeddings:** Contains text embeddings created from raw zoning data, stored in the directory defined in `config.yaml`.
- **Model Output:** Inference results from LLMs, stored in separate folders for each model (GPT-3.5, GPT-4).
- **Enriched Sample Data:** A merged dataset of municipality characteristics, zoning regulations, and additional variables used for analysis.

## Results

The `results` folder contains the outputs of model runs and visualizations:

- **Tables Folder:** Contains Excel files with table outputs from the analysis.
- **Figures Folder:** Contains images of charts and maps generated from the zoning analysis.

Tables and figures can be recreated by running the appropriate scripts in the `Table and Figures Code` section.

## Modern run: Wheaton, Illinois

This run tests whether a 2026 non-LLM stack can replace the original OpenAI embeddings plus GPT-3.5 and GPT-4 pipeline on 1 of the 5,805 sample municipalities.

### Pipeline and cost

The runner is `modern/wheaton_run.py`. It converts ordinance PDFs with Cloudflare `to-markdown`, filters pages with TypeSafe Jev 1.14 `Noul` screens, and extracts values with Jev 1.14 `Choice` probes. It uses no OpenAI calls, no Cohere calls, and no vector embeddings. Every request and response is saved under `modern/logs/`.

| Component | Original 2023 stack | Modern 2026 run |
| --- | --- | --- |
| Document parsing | Raw text extraction | Cloudflare `to-markdown` |
| Page retrieval | OpenAI embeddings | Jev 1.14 `Noul` screen on every chunk |
| Answer extraction | GPT-3.5 and GPT-4 | Jev 1.14 `Choice` on hit chunks only |
| Ground truth | None shipped | Confidence scores only, no accuracy label |
| Model spend | Not recorded per town | About $0.04 for Wheaton |

Source input covers all 31 ordinance articles from the city DocumentCenter, converted to 117,971 Markdown tokens.

### Binary and numeric results

Binary questions at high confidence:

| Question | Answer | Confidence |
| --- | --- | --- |
| Multifamily allowed | Yes | 0.99 |
| Mixed use allowed | Yes | 0.96 |
| Age-restricted housing | Yes | 0.95 |
| Flexible zoning by special permit | Yes | 0.95 |
| Flexible zoning by right | No | 0.06 |
| Townhouses as an allowed use | No | 0.18 |
| Lot-area definition present | No | 0.17 |
| Conversion to multifamily | Review band | 0.39 |
| Hearing requirements | Review band | 0.38 |
| Accessory apartments | No evidence in code | N/A |
| Affordable mandates | No evidence in code | N/A |
| Permit caps | No evidence in code | N/A |

Minimum lot sizes for residential districts:

| District | Lot size in sq ft | Confidence |
| --- | --- | --- |
| R-1 | 43,560 | 0.94 or higher |
| R-2 | 14,000 | 0.94 or higher |
| R-3 | 10,000 | 0.94 or higher |
| R-4 | 7,260 | 0.94 or higher |
| R-5 | 6,500 | 0.94 or higher |
| R-6 | 6,500 | 0.94 or higher |
| R-7 | 6,500 | 0.94 or higher |

Other numeric questions:

| Question | Answer | Confidence |
| --- | --- | --- |
| District count | 19 | 0.24 |
| Longest frontage | 125 feet | 0.48 |
| Approval steps | 5 | 0.18 |
| Governing bodies | 1 | 0.64 |
| Max review wait | 60 days | 0.85 |

### Converter check on schedule tables

A separate converter check ran on Ansonia, Barkhamsted, and Andover schedule pages. On pages with footnote glue such as `600001`, flat text returns the right answer at review-band confidence. Pipe tables return the right answer at full confidence.

### Run the modern script

Set `TYPESAFE_API_KEY` in `.env`, then run:

```bash
python3 modern/wheaton_run.py
```

## Contact and License

**Contact Information**  
For any inquiries, please contact [dm4766@stern.nyu.edu](mailto:dm4766@stern.nyu.edu).

**License**  
This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for more details.

