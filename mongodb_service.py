"""
MongoDB service for database operations
Handles connection management and provides CRUD operations
"""
import os
from typing import Optional, Dict, Any, List
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection
from pymongo.errors import ConnectionFailure, OperationFailure
import logging

logger = logging.getLogger(__name__)

class MongoDBService:
    """Service for MongoDB operations"""
    
    def __init__(self, connection_string: str, database_name: Optional[str] = None):
        """
        Initialize MongoDB service
        
        Args:
            connection_string: MongoDB connection string
            database_name: Optional database name (if not in connection string)
        """
        self.connection_string = connection_string
        self.database_name = database_name
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None
        
    def connect(self) -> bool:
        """
        Connect to MongoDB
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            self.client = MongoClient(
                self.connection_string,
                serverSelectionTimeoutMS=5000
            )
            # Test connection
            self.client.admin.command('ping')
            
            # Extract database name from connection string or use provided
            if not self.database_name:
                # Try to extract from connection string
                if '/' in self.connection_string:
                    parts = self.connection_string.split('/')
                    if len(parts) > 1 and parts[-1]:
                        self.database_name = parts[-1].split('?')[0]
                    else:
                        self.database_name = 'admin'
                else:
                    self.database_name = 'admin'
            
            self.db = self.client[self.database_name]
            logger.info(f"Connected to MongoDB database: {self.database_name}")
            return True
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error connecting to MongoDB: {str(e)}")
            return False
    
    def disconnect(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            logger.info("Disconnected from MongoDB")
    
    def list_collections(self) -> List[str]:
        """
        List all collections in the database
        
        Returns:
            List of collection names
        """
        if self.db is None:
            raise RuntimeError("Not connected to database")
        return self.db.list_collection_names()
    
    def get_collection(self, collection_name: str) -> Collection:
        """
        Get a collection object
        
        Args:
            collection_name: Name of the collection
            
        Returns:
            Collection object
        """
        if self.db is None:
            raise RuntimeError("Not connected to database")
        return self.db[collection_name]
    
    def create_collection(self, collection_name: str, **kwargs) -> bool:
        """
        Create a new collection
        
        Args:
            collection_name: Name of the collection
            **kwargs: Additional options for collection creation
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.db is None:
                raise RuntimeError("Not connected to database")
            self.db.create_collection(collection_name, **kwargs)
            logger.info(f"Created collection: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to create collection {collection_name}: {str(e)}")
            return False
    
    def drop_collection(self, collection_name: str) -> bool:
        """
        Drop a collection
        
        Args:
            collection_name: Name of the collection
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.db is None:
                raise RuntimeError("Not connected to database")
            self.db.drop_collection(collection_name)
            logger.info(f"Dropped collection: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to drop collection {collection_name}: {str(e)}")
            return False
    
    def insert_one(self, collection_name: str, document: Dict[str, Any]) -> Optional[str]:
        """
        Insert a single document
        
        Args:
            collection_name: Name of the collection
            document: Document to insert
            
        Returns:
            Inserted document ID or None if failed
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.insert_one(document)
            logger.info(f"Inserted document into {collection_name} with ID: {result.inserted_id}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Failed to insert document: {str(e)}")
            return None
    
    def insert_many(self, collection_name: str, documents: List[Dict[str, Any]]) -> List[str]:
        """
        Insert multiple documents
        
        Args:
            collection_name: Name of the collection
            documents: List of documents to insert
            
        Returns:
            List of inserted document IDs
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.insert_many(documents)
            logger.info(f"Inserted {len(result.inserted_ids)} documents into {collection_name}")
            return [str(id) for id in result.inserted_ids]
        except Exception as e:
            logger.error(f"Failed to insert documents: {str(e)}")
            return []
    
    def find_one(self, collection_name: str, filter: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Find a single document
        
        Args:
            collection_name: Name of the collection
            filter: Query filter
            
        Returns:
            Document or None if not found
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.find_one(filter)
            if result and '_id' in result:
                result['_id'] = str(result['_id'])
            return result
        except Exception as e:
            logger.error(f"Failed to find document: {str(e)}")
            return None
    
    def find_many(self, collection_name: str, filter: Dict[str, Any] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Find multiple documents
        
        Args:
            collection_name: Name of the collection
            filter: Query filter (default: empty dict for all)
            limit: Maximum number of documents to return
            
        Returns:
            List of documents
        """
        try:
            collection = self.get_collection(collection_name)
            if filter is None:
                filter = {}
            cursor = collection.find(filter).limit(limit)
            results = []
            for doc in cursor:
                if '_id' in doc:
                    doc['_id'] = str(doc['_id'])
                results.append(doc)
            logger.info(f"Found {len(results)} documents in {collection_name}")
            return results
        except Exception as e:
            logger.error(f"Failed to find documents: {str(e)}")
            return []
    
    def update_one(self, collection_name: str, filter: Dict[str, Any], update: Dict[str, Any]) -> bool:
        """
        Update a single document
        
        Args:
            collection_name: Name of the collection
            filter: Query filter
            update: Update operations (use $set, $unset, etc.)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.update_one(filter, update)
            logger.info(f"Updated {result.modified_count} document(s) in {collection_name}")
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Failed to update document: {str(e)}")
            return False
    
    def update_many(self, collection_name: str, filter: Dict[str, Any], update: Dict[str, Any]) -> int:
        """
        Update multiple documents
        
        Args:
            collection_name: Name of the collection
            filter: Query filter
            update: Update operations
            
        Returns:
            Number of documents modified
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.update_many(filter, update)
            logger.info(f"Updated {result.modified_count} document(s) in {collection_name}")
            return result.modified_count
        except Exception as e:
            logger.error(f"Failed to update documents: {str(e)}")
            return 0
    
    def delete_one(self, collection_name: str, filter: Dict[str, Any]) -> bool:
        """
        Delete a single document
        
        Args:
            collection_name: Name of the collection
            filter: Query filter
            
        Returns:
            True if successful, False otherwise
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.delete_one(filter)
            logger.info(f"Deleted {result.deleted_count} document(s) from {collection_name}")
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Failed to delete document: {str(e)}")
            return False
    
    def delete_many(self, collection_name: str, filter: Dict[str, Any]) -> int:
        """
        Delete multiple documents
        
        Args:
            collection_name: Name of the collection
            filter: Query filter
            
        Returns:
            Number of documents deleted
        """
        try:
            collection = self.get_collection(collection_name)
            result = collection.delete_many(filter)
            logger.info(f"Deleted {result.deleted_count} document(s) from {collection_name}")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Failed to delete documents: {str(e)}")
            return 0
    
    def get_collection_schema(self, collection_name: str, sample_size: int = 10) -> Dict[str, Any]:
        """
        Infer schema from collection documents
        
        Args:
            collection_name: Name of the collection
            sample_size: Number of documents to sample for schema inference
            
        Returns:
            Dictionary describing the schema
        """
        try:
            collection = self.get_collection(collection_name)
            sample_docs = list(collection.find().limit(sample_size))
            
            if not sample_docs:
                return {"collection": collection_name, "fields": [], "empty": True}
            
            # Analyze field types
            field_types = {}
            for doc in sample_docs:
                for key, value in doc.items():
                    if key == '_id':
                        continue
                    if key not in field_types:
                        field_types[key] = set()
                    field_types[key].add(type(value).__name__)
            
            schema = {
                "collection": collection_name,
                "fields": [
                    {
                        "name": key,
                        "types": list(types)
                    }
                    for key, types in field_types.items()
                ],
                "sample_count": len(sample_docs),
                "total_count": collection.count_documents({})
            }
            
            return schema
        except Exception as e:
            logger.error(f"Failed to get schema for {collection_name}: {str(e)}")
            return {"collection": collection_name, "error": str(e)}

