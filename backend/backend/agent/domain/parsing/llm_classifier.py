"""
LLM Classification Module
Handles document classification using Groq API.
"""
import os
import json
from typing import Dict, Any

import requests
from dotenv import load_dotenv


class LLMClassifier:
    def __init__(self, groq_api_key: str = None, temperature: float = 0):

        load_dotenv()

        self.api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("Groq API key required. Set GROQ_API_KEY in .env or pass as argument.")

        self.temperature = temperature
        self.model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        self.base_url = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
        self.timeout = float(os.getenv("GROQ_TIMEOUT", "60"))
    
    def classify_text(self, text: str, classification_prompt: str = None) -> Dict[str, Any]:
        """
        Send extracted text to Groq LLM for classification and structured extraction.
        
        Args:
            text: The extracted text to classify
            classification_prompt: Custom prompt for classification (optional)
            
        Returns:
            Dictionary containing the classified data in JSON format
        """
        if not text or text.strip() == "":
            return {
                "extracted_text": {},
                "field_names": [],
                "identifier": ""
            }
        
        if not classification_prompt:
            classification_prompt = """
            Analyze the following document text and extract key information.
            Identify ALL field names/labels present in the document.
            
            Return the results in JSON format with these fields:
            - extracted_text: (dictionary of field_name: field_value pairs)
            - field_names: (list of just the field names for clustering purposes)
            - identifier: (name of a key field to identify the document, e.g., "ID Number")
            
            Document text:
            """
        
        prompt = f"{classification_prompt}\n\n{text}\n\nProvide response in valid JSON format only. Do not wrap in markdown code blocks."
        
        try:
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "Return only valid JSON. Do not wrap in markdown code blocks.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": self.temperature,
                "max_tokens": int(os.getenv("GROQ_MAX_TOKENS", "2048")),
                "top_p": 1,
                "stream": False,
            }

            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()

            choices = data.get("choices", [])
            response_text = ""
            if choices:
                response_text = (choices[0].get("message") or {}).get("content", "")
            response_text = response_text.strip()

            if not response_text:
                return {
                    "error": "Empty response from LLM",
                    "extracted_text": {},
                    "field_names": [],
                    "identifier": ""
                }
            
            # Remove markdown code blocks if present (```json ... ``` or ``` ... ```)
            if response_text.startswith("```"):
                # Find the first newline after opening ```
                first_newline = response_text.find('\n')
                if first_newline != -1:
                    response_text = response_text[first_newline + 1:]
                # Remove closing ```
                if response_text.endswith("```"):
                    response_text = response_text[:-3].strip()
            
            # Extract JSON from response (handles cases where LLM adds extra text)
            json_start = response_text.find('{')
            json_end = response_text.rfind('}') + 1
            
            if json_start != -1 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                parsed_json = json.loads(json_str)
                
                # Ensure required fields exist
                if "field_names" not in parsed_json:
                    parsed_json["field_names"] = list(parsed_json.get("extracted_text", {}).keys())
                if "identifier" not in parsed_json:
                    parsed_json["identifier"] = ""
                
                return parsed_json
            else:
                return json.loads(response_text)
                
        except json.JSONDecodeError as e:
            # Try to salvage partial response
            try:
                # If response was truncated, try to close it properly
                json_start = response_text.find('{')
                if json_start != -1:
                    # Count braces to see if it's balanced
                    open_braces = response_text.count('{')
                    close_braces = response_text.count('}')
                    
                    if open_braces > close_braces:
                        # Try to close unbalanced braces
                        response_text = response_text + ('}' * (open_braces - close_braces))
                        return json.loads(response_text[json_start:])
            except:
                pass
            
            return {
                "error": "Failed to parse JSON response",
                "raw_response": response_text[:500],  # Limit to first 500 chars
                "details": str(e),
                "extracted_text": {},
                "field_names": [],
                "identifier": ""
            }
        except Exception as e:
            return {
                "error": "LLM classification failed",
                "details": str(e),
                "extracted_text": {},
                "field_names": [],
                "identifier": ""
            }
    
    def classify_document(self, document: Dict[str, Any], classification_prompt: str = None) -> Dict[str, Any]:
        """
        Classify a single document that already has OCR text extracted.
        
        Args:
            document: Dictionary with 'raw_text' and other metadata
            classification_prompt: Custom prompt for classification (optional)
            
        Returns:
            Document dictionary with classification fields merged directly
        """
        extracted_text = document.get("raw_text", "")
        
        classification = self.classify_text(extracted_text, classification_prompt)
        
        # Merge classification fields directly into document (no wrapper)
        document.update(classification)
        return document
