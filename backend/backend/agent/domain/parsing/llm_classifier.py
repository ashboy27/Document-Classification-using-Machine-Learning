"""
LLM Classification Module
Handles document classification using Google Gemini API.
"""
import os
import json
from dotenv import load_dotenv
from typing import Dict, Any
import google.generativeai as genai


class LLMClassifier:
    def __init__(self, gemini_api_key: str = None, temperature: float = 0):

        load_dotenv()
        
        self.api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("Gemini API key required. Set GEMINI_API_KEY in .env or pass as argument.")
        
        genai.configure(api_key=self.api_key)
        self.temperature = temperature
        
        # Initialize model with generation config
        generation_config = genai.GenerationConfig(
            temperature=self.temperature,
            top_p=0,
            top_k=1,
            max_output_tokens=2048,
        )
        
        # Configure safety settings to be less restrictive
        # This prevents blocking legitimate document content
        safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE"
            }
        ]
        
        self.model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            generation_config=generation_config,
            safety_settings=safety_settings
        )
    
    def classify_text(self, text: str, classification_prompt: str = None) -> Dict[str, Any]:
        """
        Send extracted text to Gemini LLM for classification and structured extraction.
        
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
            response = self.model.generate_content(prompt)
            if not response.parts:
                return {
                    "error": "Empty response from LLM",
                    "extracted_text": {},
                    "field_names": [],
                    "identifier": ""
                }
            response_text = response.text.strip()
            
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
