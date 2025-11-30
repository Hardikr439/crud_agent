"""
CRUD AI Agent Service using Gemini 2.5 Flash
Handles natural language queries and performs MongoDB CRUD operations
"""
import os
import json
import re
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv
try:
    from google import genai  # type: ignore
except ImportError:
    # Fallback for older package name if needed
    import google.generativeai as genai  # type: ignore
from mongodb_service import MongoDBService
from role_based_access import Role, Operation, PermissionManager
import logging

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)

class ServiceResult:
    """Result object for agent operations"""
    def __init__(self, success: bool, message: str, data: Any = None, operation: Optional[str] = None):
        self.success = success
        self.message = message
        self.data = data
        self.operation = operation
        self.raw = {
            "success": success,
            "message": message,
            "data": data,
            "operation": operation
        }
        self.json_dict = self.raw

class AgenticService:
    """CRUD AI Agent Service using Gemini 2.5 Flash"""
    
    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)
        self.mongo_service: Optional[MongoDBService] = None
        self.role: Optional[Role] = None
        self.client = None
        self._initialize_gemini()
    
    def _initialize_gemini(self):
        """Initialize Gemini client using the official SDK
        
        The client automatically picks up GEMINI_API_KEY from environment variable.
        The API key should be set in .env file and will be loaded via load_dotenv().
        See: https://ai.google.dev/gemini-api/docs/quickstart
        """
        # GEMINI_API_KEY is loaded from .env file via load_dotenv() at module level
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            self.logger.warning("GEMINI_API_KEY not set in .env file, Gemini features will be limited")
            return
        
        try:
            # The client automatically picks up GEMINI_API_KEY from environment
            # Per docs: https://ai.google.dev/gemini-api/docs/quickstart
            self.client = genai.Client(api_key=api_key)
            self.logger.info("Initialized Gemini client (using gemini-2.5-flash model)")
        except Exception as e:
            self.logger.error(f"Failed to initialize Gemini client: {str(e)}")
            self.client = None
    
    def _setup_database(self, connection_string: str, database_name: Optional[str] = None):
        """
        Setup MongoDB connection
        
        Args:
            connection_string: MongoDB connection string
            database_name: Optional database name
        """
        self.mongo_service = MongoDBService(connection_string, database_name)
        if not self.mongo_service.connect():
            raise RuntimeError("Failed to connect to MongoDB")
        self.logger.info("MongoDB connection established")
    
    def _parse_user_query(self, query: str) -> Dict[str, Any]:
        """
        Use Gemini to parse user query and determine CRUD operation
        
        Args:
            query: Natural language query from user
            
        Returns:
            Dictionary with operation details
        """
        if not self.client:
            raise RuntimeError("Gemini client not initialized. Please set GEMINI_API_KEY")
        
        # Get available collections
        collections = []
        if self.mongo_service:
            try:
                collections = self.mongo_service.list_collections()
            except:
                pass
        
        # Create prompt for Gemini
        system_prompt = f"""You are a MongoDB CRUD assistant. Parse the user's natural language query and determine:
1. The operation type (CREATE, READ, UPDATE, DELETE, CREATE_COLLECTION, DROP_COLLECTION, LIST_COLLECTIONS, GET_SCHEMA)
2. The collection name
3. The filter/query conditions (for READ, UPDATE, DELETE)
4. The data to insert/update (for CREATE, UPDATE)

Available collections: {', '.join(collections) if collections else 'None (database may be empty)'}

User role: {self.role.value if self.role else 'unknown'}

Return a JSON object with this structure:
{{
    "operation": "CREATE|READ|UPDATE|DELETE|CREATE_COLLECTION|DROP_COLLECTION|LIST_COLLECTIONS|GET_SCHEMA",
    "collection": "collection_name",
    "filter": {{"key": "value"}},  // for READ, UPDATE, DELETE
    "data": {{"key": "value"}},     // for CREATE, UPDATE
    "options": {{}}                 // additional options
}}

Examples:
- "Create a new patient named John Doe with age 30" -> {{"operation": "CREATE", "collection": "patients", "data": {{"name": "John Doe", "age": 30}}}}
- "Find all appointments for patient ID 123" -> {{"operation": "READ", "collection": "appointments", "filter": {{"patient_id": "123"}}}}
- "Update patient John's age to 31" -> {{"operation": "UPDATE", "collection": "patients", "filter": {{"name": "John"}}, "data": {{"$set": {{"age": 31}}}}}}
- "Delete appointment with ID abc123" -> {{"operation": "DELETE", "collection": "appointments", "filter": {{"_id": "abc123"}}}}
- "List all collections" -> {{"operation": "LIST_COLLECTIONS"}}
- "Show me the schema of the patients collection" -> {{"operation": "GET_SCHEMA", "collection": "patients"}}
- "Create a new collection called doctors" -> {{"operation": "CREATE_COLLECTION", "collection": "doctors"}}

User query: {query}

Return ONLY valid JSON, no additional text."""

        response_text = ""
        try:
            # Use the official SDK method as per https://ai.google.dev/gemini-api/docs/quickstart
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=system_prompt
            )
            response_text = response.text.strip()
            
            # Clean up response (remove markdown code blocks if present)
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()
            
            parsed = json.loads(response_text)
            self.logger.info(f"Parsed query: {parsed}")
            return parsed
        except json.JSONDecodeError as e:
            error_msg = f"Failed to parse Gemini response as JSON: {response_text[:200] if response_text else 'No response text'}"
            self.logger.error(error_msg)
            raise ValueError(f"Failed to parse AI response: {str(e)}")
        except Exception as e:
            self.logger.error(f"Error calling Gemini: {str(e)}")
            raise RuntimeError(f"AI service error: {str(e)}")
    
    def _execute_operation(self, parsed_query: Dict[str, Any]) -> ServiceResult:
        """
        Execute the parsed CRUD operation
        
        Args:
            parsed_query: Parsed query from Gemini
            
        Returns:
            ServiceResult with operation result
        """
        if not self.mongo_service:
            return ServiceResult(False, "Database not connected", None, "error")
        
        operation_str = parsed_query.get("operation", "").upper()
        collection_name = parsed_query.get("collection", "")
        
        # Validate operation
        try:
            operation = Operation(operation_str.lower())
        except ValueError:
            return ServiceResult(False, f"Invalid operation: {operation_str}", None, "error")
        
        # Check permissions
        if not self.role:
            return ServiceResult(False, "User role not set", None, operation_str)
        
        # Pass None as Optional[str] for collection_name when empty
        collection_name_or_none: Optional[str] = collection_name if collection_name else None
        is_allowed, error_msg = PermissionManager.validate_operation(
            self.role, operation, collection_name_or_none
        )
        if not is_allowed:
            return ServiceResult(False, error_msg, None, operation_str)
        
        try:
            if operation == Operation.CREATE:
                data = parsed_query.get("data", {})
                if not data:
                    return ServiceResult(False, "No data provided for CREATE operation", None, "CREATE")
                doc_id = self.mongo_service.insert_one(collection_name, data)
                if doc_id:
                    return ServiceResult(True, f"Document created successfully", {"_id": doc_id}, "CREATE")
                else:
                    return ServiceResult(False, "Failed to create document", None, "CREATE")
            
            elif operation == Operation.READ:
                filter_dict = parsed_query.get("filter", {})
                limit = parsed_query.get("options", {}).get("limit", 100)
                results = self.mongo_service.find_many(collection_name, filter_dict, limit)
                return ServiceResult(True, f"Found {len(results)} document(s)", results, "READ")
            
            elif operation == Operation.UPDATE:
                filter_dict = parsed_query.get("filter", {})
                data = parsed_query.get("data", {})
                if not data:
                    return ServiceResult(False, "No update data provided", None, "UPDATE")
                # Ensure $set is used if not provided
                if not any(key.startswith("$") for key in data.keys()):
                    data = {"$set": data}
                updated = self.mongo_service.update_one(collection_name, filter_dict, data)
                if updated:
                    return ServiceResult(True, "Document updated successfully", None, "UPDATE")
                else:
                    return ServiceResult(False, "No document matched the filter or update failed", None, "UPDATE")
            
            elif operation == Operation.DELETE:
                filter_dict = parsed_query.get("filter", {})
                deleted = self.mongo_service.delete_one(collection_name, filter_dict)
                if deleted:
                    return ServiceResult(True, "Document deleted successfully", None, "DELETE")
                else:
                    return ServiceResult(False, "No document matched the filter or delete failed", None, "DELETE")
            
            elif operation == Operation.CREATE_COLLECTION:
                if not collection_name:
                    return ServiceResult(False, "Collection name required", None, "CREATE_COLLECTION")
                success = self.mongo_service.create_collection(collection_name)
                if success:
                    return ServiceResult(True, f"Collection '{collection_name}' created successfully", None, "CREATE_COLLECTION")
                else:
                    return ServiceResult(False, f"Failed to create collection '{collection_name}'", None, "CREATE_COLLECTION")
            
            elif operation == Operation.DROP_COLLECTION:
                if not collection_name:
                    return ServiceResult(False, "Collection name required", None, "DROP_COLLECTION")
                success = self.mongo_service.drop_collection(collection_name)
                if success:
                    return ServiceResult(True, f"Collection '{collection_name}' dropped successfully", None, "DROP_COLLECTION")
                else:
                    return ServiceResult(False, f"Failed to drop collection '{collection_name}'", None, "DROP_COLLECTION")
            
            elif operation == Operation.LIST_COLLECTIONS:
                collections = self.mongo_service.list_collections()
                return ServiceResult(True, f"Found {len(collections)} collection(s)", {"collections": collections}, "LIST_COLLECTIONS")
            
            elif operation == Operation.GET_SCHEMA:
                if not collection_name:
                    return ServiceResult(False, "Collection name required", None, "GET_SCHEMA")
                schema = self.mongo_service.get_collection_schema(collection_name)
                return ServiceResult(True, f"Schema for collection '{collection_name}'", schema, "GET_SCHEMA")
            
            else:
                return ServiceResult(False, f"Operation '{operation_str}' not implemented", None, operation_str)
        
        except Exception as e:
            self.logger.error(f"Error executing operation: {str(e)}", exc_info=True)
            return ServiceResult(False, f"Error executing operation: {str(e)}", None, operation_str)
    
    async def execute_task(self, input_data: dict) -> ServiceResult:
        """
        Execute CRUD task based on input data
        
        Args:
            input_data: Dictionary containing:
                - query: Natural language query
                - database_url: MongoDB connection string
                - role: User role (employee/patient)
                - database_name: Optional database name
                
        Returns:
            ServiceResult with operation result
        """
        try:
            # Extract input parameters
            query = input_data.get("query", "")
            database_url = input_data.get("database_url", "")
            role_str = input_data.get("role", "patient")
            database_name = input_data.get("database_name")
            
            if not query:
                return ServiceResult(False, "Query is required", None, "error")
            
            if not database_url:
                return ServiceResult(False, "database_url is required", None, "error")
            
            # Set role
            self.role = PermissionManager.get_role_from_string(role_str)
            self.logger.info(f"User role: {self.role.value}")
            
            # Setup database connection
            self._setup_database(database_url, database_name)
            
            try:
                # Parse query using Gemini
                parsed_query = self._parse_user_query(query)
                
                # Execute operation
                result = self._execute_operation(parsed_query)
                
                return result
            finally:
                # Always disconnect
                if self.mongo_service:
                    self.mongo_service.disconnect()
        
        except Exception as e:
            self.logger.error(f"Error in execute_task: {str(e)}", exc_info=True)
            return ServiceResult(False, f"Task execution failed: {str(e)}", None, "error")

def get_agentic_service(logger=None):
    """
    Factory function to get the CRUD agent service
    
    Args:
        logger: Optional logger instance
        
    Returns:
        AgenticService instance
    """
    return AgenticService(logger)
