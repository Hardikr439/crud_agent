"""
Role-based access control for CRUD operations
Defines permissions for different user roles
"""
from enum import Enum
from typing import Dict, List, Set, Any, Optional
import logging

logger = logging.getLogger(__name__)

class Role(Enum):
    """User roles"""
    EMPLOYEE = "employee"
    PATIENT = "patient"

class Operation(Enum):
    """CRUD operations"""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    CREATE_COLLECTION = "create_collection"
    DROP_COLLECTION = "drop_collection"
    LIST_COLLECTIONS = "list_collections"
    GET_SCHEMA = "get_schema"
    MODIFY_SCHEMA = "modify_schema"

class PermissionManager:
    """Manages role-based permissions"""
    
    # Define permissions for each role
    ROLE_PERMISSIONS: Dict[Role, Set[Operation]] = {
        Role.EMPLOYEE: {
            Operation.CREATE,
            Operation.READ,
            Operation.UPDATE,
            Operation.DELETE,
            Operation.CREATE_COLLECTION,
            Operation.DROP_COLLECTION,
            Operation.LIST_COLLECTIONS,
            Operation.GET_SCHEMA,
            Operation.MODIFY_SCHEMA,
        },
        Role.PATIENT: {
            Operation.CREATE,  # Can create appointments
            Operation.READ,    # Can read their own data
            # UPDATE and DELETE are restricted for patients
            # No schema modification allowed
        }
    }
    
    # Define allowed collections for each role
    ROLE_COLLECTIONS: Dict[Role, Set[str]] = {
        Role.EMPLOYEE: set(),  # Empty set means all collections allowed
        Role.PATIENT: {"appointments", "patients"}  # Patients can only access these
    }
    
    @classmethod
    def has_permission(cls, role: Role, operation: Operation) -> bool:
        """
        Check if a role has permission for an operation
        
        Args:
            role: User role
            operation: Operation to check
            
        Returns:
            True if permission granted, False otherwise
        """
        return operation in cls.ROLE_PERMISSIONS.get(role, set())
    
    @classmethod
    def can_access_collection(cls, role: Role, collection_name: str) -> bool:
        """
        Check if a role can access a collection
        
        Args:
            role: User role
            collection_name: Name of the collection
            
        Returns:
            True if access allowed, False otherwise
        """
        allowed_collections = cls.ROLE_COLLECTIONS.get(role, set())
        # Empty set means all collections allowed
        if not allowed_collections:
            return True
        return collection_name.lower() in allowed_collections
    
    @classmethod
    def validate_operation(cls, role: Role, operation: Operation, collection_name: Optional[str] = None) -> tuple:
        """
        Validate if a role can perform an operation on a collection
        
        Args:
            role: User role
            operation: Operation to perform
            collection_name: Optional collection name
            
        Returns:
            Tuple of (is_allowed, error_message)
        """
        # Check operation permission
        if not cls.has_permission(role, operation):
            return False, f"Role '{role.value}' does not have permission for operation '{operation.value}'"
        
        # Check collection access if collection name provided
        if collection_name:
            if not cls.can_access_collection(role, collection_name):
                return False, f"Role '{role.value}' does not have access to collection '{collection_name}'"
        
        # Additional patient-specific restrictions
        if role == Role.PATIENT:
            # Patients can only create/read appointments, not update/delete
            if operation in [Operation.UPDATE, Operation.DELETE]:
                if collection_name and collection_name.lower() != "appointments":
                    return False, "Patients can only modify appointments"
            
            # Patients cannot modify schemas
            if operation in [Operation.CREATE_COLLECTION, Operation.DROP_COLLECTION, Operation.MODIFY_SCHEMA]:
                return False, "Patients cannot modify database schema"
        
        return True, ""
    
    @classmethod
    def get_allowed_operations(cls, role: Role) -> List[str]:
        """
        Get list of allowed operations for a role
        
        Args:
            role: User role
            
        Returns:
            List of operation names
        """
        return [op.value for op in cls.ROLE_PERMISSIONS.get(role, set())]
    
    @classmethod
    def get_role_from_string(cls, role_str: str) -> Role:
        """
        Convert string to Role enum
        
        Args:
            role_str: Role as string
            
        Returns:
            Role enum value
        """
        role_str_lower = role_str.lower().strip()
        try:
            return Role(role_str_lower)
        except ValueError:
            logger.warning(f"Invalid role string: {role_str}, defaulting to PATIENT")
            return Role.PATIENT

