import pandas as pd
import requests
import uuid
from typing import List, Dict, Any, Optional
import json
from app.database import db

FIELD_ALIASES = {
    "name": ["name", "nome", "full_name", "username", "user_name", "fullname", "display_name", "contact_name"],
    "email": ["email", "e-mail", "mail", "email_address", "e_mail", "contact_email", "user_email"],
    "password": ["password", "senha", "pass", "user_password", "initial_password", "temp_password"],
    "role": ["role", "cargo", "função", "function", "position", "title", "categoria", "job_title", "department"]
}


def identify_fields(headers: List[str]) -> Dict[str, str]:
    """Maps actual column names to expected database fields"""
    mapping = {}
    for target_field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            for header in headers:
                if header.strip().lower() == alias.lower():
                    mapping[target_field] = header
    return mapping

def import_users_from_spreadsheet(file_path: str, organization_name: str) -> List[Dict[str, Any]]:
    """ORIGINAL FUNCTION: Imports users from an Excel or CSV spreadsheet using native SQL"""
    created_users = []
    org_id = _get_organization_id(organization_name)
    if not org_id:
        print(f"Organization '{organization_name}' not found.")
        return []

    try:
        if file_path.endswith(".xlsx"):
            df = pd.read_excel(file_path)
        elif file_path.endswith(".csv"):
            df = pd.read_csv(file_path)
        else:
            print("Unsupported file format.")
            return []
    except Exception as e:
        print(f"Error reading file: {e}")
        return []

    headers = df.columns.tolist()
    field_map = identify_fields(headers)

    with db.get_connection() as conn:
        with conn.cursor() as cursor:
            for _, row in df.iterrows():
                try:
                    name = row.get(field_map.get("name"))
                    email = row.get(field_map.get("email"))
                    password = row.get(field_map.get("password")) or "default123"
                    role = row.get(field_map.get("role"))

                    if not name or not email or not role:
                        print(f"Skipping incomplete row: {row}")
                        continue

                    cursor.execute("""
                        SELECT 1 FROM public.users 
                        WHERE email = %s AND organization_id = %s AND deleted_at IS NULL
                    """, (str(email).strip().lower(), org_id))
                    if cursor.fetchone():
                        print(f"User already exists: {email}")
                        continue

                    user_id = str(uuid.uuid4())
                    cursor.execute("""
                        INSERT INTO public.users (id, name, email, password, role, organization_id, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                        RETURNING id, name, email, role, created_at, updated_at
                    """, (
                        user_id,
                        str(name).strip(),
                        str(email).strip().lower(),
                        str(password),
                        str(role).strip(),
                        org_id
                    ))

                    result = cursor.fetchone()
                    if result:
                        created_users.append(dict(result))

                except Exception as e:
                    print(f"Error importing row: {e}")
                    continue

            conn.commit()

    print(f"Import completed with {len(created_users)} users.")
    return created_users

def import_users_from_api(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Imports users from a configurable external API using native SQL.
    Config must include: organization_name, url, auth_type, auth_token, field_mapping
    """
    created_users = []
    organization_name = config.get("organization_name")
    if not organization_name:
        print("Organization name is required in config.")
        return []
        
    org_id = _get_organization_id(organization_name)
    if not org_id:
        print(f"Organization '{organization_name}' not found.")
        return []
    
    headers = {}
    if config.get("auth_type") == "Bearer":
        headers["Authorization"] = f"Bearer {config['auth_token']}"
    elif config.get("auth_type") == "Basic":
        headers["Authorization"] = f"Basic {config['auth_token']}"
    elif config.get("auth_type") == "APIKey":
        headers["x-api-key"] = config["auth_token"]
    
    try:
        response = requests.get(config["url"], headers=headers)
        response.raise_for_status()
        data = response.json()
    except Exception as e:
        print(f"Error fetching API data: {e}")
        return []
    
    with db.get_connection() as conn:
        with conn.cursor() as cursor:
            for item in data:
                try:
                    name = item.get(config["field_mapping"].get("name"))
                    email = item.get(config["field_mapping"].get("email"))
                    password = item.get(config["field_mapping"].get("password")) or "default123"
                    role = item.get(config["field_mapping"].get("role"))
                    
                    if not name or not email or not role:
                        print(f"Skipping incomplete entry: {item}")
                        continue
                    
                    cursor.execute("""
                        SELECT 1 FROM public.users 
                        WHERE email = %s AND organization_id = %s AND deleted_at IS NULL
                    """, (str(email).strip().lower(), org_id))
                    if cursor.fetchone():
                        print(f"User already exists: {email}")
                        continue
                    
                    user_id = str(uuid.uuid4())
                    cursor.execute("""
                        INSERT INTO public.users (id, name, email, password, role, organization_id, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                        RETURNING id, name, email, role, created_at, updated_at
                    """, (
                        user_id,
                        str(name).strip(),
                        str(email).strip().lower(),
                        str(password),
                        str(role).strip(),
                        org_id
                    ))
                    
                    result = cursor.fetchone()
                    if result:
                        created_users.append(dict(result))
                        
                except Exception as e:
                    print(f"Error importing user: {e}")
                    continue
                    
            conn.commit()
    
    print(f"API import completed with {len(created_users)} users.")
    return created_users


def _get_organization_id(organization_name: str) -> Optional[str]:
    """
    INTERNAL: Convert organization name to ID by querying public.organizations table.
    USERS SHOULD NEVER SEE OR USE ORGANIZATION IDs DIRECTLY.
    """
    try:
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM public.organizations WHERE name = %s AND deleted_at IS NULL",
                    (organization_name,)
                )
                result = cursor.fetchone()
                return result[0] if result else None
    except Exception as e:
        print(f"Error getting organization ID: {e}")
        return None

def _validate_organization_exists(organization_name: str) -> bool:
    """INTERNAL: Validate if organization exists without exposing ID"""
    return _get_organization_id(organization_name) is not None

# ENHANCED FUNCTIONALITY
class UserImportService:
    def __init__(self):
        self.field_aliases = FIELD_ALIASES

    def identify_fields_from_headers(self, headers: List[str]) -> Dict[str, str]:
        """Enhanced field identification with better matching"""
        mapping = {}
        headers_lower = [header.strip().lower() for header in headers]
        
        for target_field, aliases in self.field_aliases.items():
            for alias in aliases:
                if alias.lower() in headers_lower:
                    original_header = headers[headers_lower.index(alias.lower())]
                    mapping[target_field] = original_header
                    break
        return mapping

    def import_users_from_spreadsheet_enhanced(self, file_path: str, organization_name: str) -> Dict[str, Any]:
        """Enhanced version with better error handling and reporting"""
        result = {
            'success': False,
            'imported_count': 0,
            'total_processed': 0,
            'errors': [],
            'imported_users': []
        }
        
        try:
            users = import_users_from_spreadsheet(file_path, organization_name)
            result['imported_count'] = len(users)
            result['imported_users'] = users
            result['success'] = True
            result['total_processed'] = len(users)  # Simplified count
        except Exception as e:
            result['errors'].append(str(e))
        
        return result

    def import_users_from_api_enhanced(self, config: Dict[str, Any], auto_detect: bool = False) -> Dict[str, Any]:
        """
        Enhanced API import with auto-detection and better error handling
        """
        result = {
            'success': False,
            'imported_count': 0,
            'total_processed': 0,
            'errors': [],
            'imported_users': [],
            'auto_detected': False
        }

        # If auto-detection is enabled and field mapping is incomplete
        if auto_detect and (not config.get('field_mapping') or not all(config['field_mapping'].values())):
            
            analysis = self.analyze_api_structure(config)
            if analysis['success']:
                # Use auto-detected mapping for missing fields
                if not config.get('field_mapping'):
                    config['field_mapping'] = {}
                
                for field_type, field_path in analysis['suggested_mapping'].items():
                    if field_type not in config['field_mapping'] or not config['field_mapping'][field_type]:
                        config['field_mapping'][field_type] = field_path
                
                result['auto_detected'] = True

        
        try:
            users = import_users_from_api(config)
            result['imported_count'] = len(users)
            result['imported_users'] = users
            result['success'] = len(users) > 0
            result['total_processed'] = len(users)  
        except Exception as e:
            result['errors'].append(str(e))
        
        return result

    def analyze_api_structure(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze API response structure and suggest field mappings"""
        result = {
            'success': False,
            'suggested_mapping': {},
            'available_fields': [],
            'sample_data': None,
            'errors': []
        }

        try:
            headers = {}
            auth_type = config.get("auth_type", "")
            auth_token = config.get("auth_token", "")
            
            if auth_type == "Bearer":
                headers["Authorization"] = f"Bearer {auth_token}"
            elif auth_type == "Basic":
                headers["Authorization"] = f"Basic {auth_token}"
            elif auth_type == "APIKey":
                headers["x-api-key"] = auth_token

            response = requests.get(config["url"], headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()

            if data and isinstance(data, list) and len(data) > 0:
                first_item = data[0]
                result['available_fields'] = self._get_all_keys(first_item)
                result['suggested_mapping'] = self._suggest_field_mapping(first_item)
                result['sample_data'] = first_item
                result['success'] = True

        except Exception as e:
            result['errors'].append(str(e))

        return result

    def _get_all_keys(self, obj: Dict[str, Any], parent_key: str = '') -> List[str]:
        """Get all keys from nested dictionary"""
        keys = []
        for key, value in obj.items():
            full_key = f"{parent_key}.{key}" if parent_key else key
            keys.append(full_key)
            if isinstance(value, dict):
                keys.extend(self._get_all_keys(value, full_key))
        return keys

    def _suggest_field_mapping(self, item: Dict[str, Any]) -> Dict[str, str]:
        """Suggest field mapping based on field aliases"""
        mapping = {}
        all_keys = self._get_all_keys(item)
        
        for target_field, aliases in self.field_aliases.items():
            for alias in aliases:
                for key in all_keys:
                    key_name = key.split('.')[-1].lower()
                    if alias.lower() == key_name:
                        mapping[target_field] = key
                        break
                if target_field in mapping:
                    break
        return mapping

    def save_api_configuration(self, organization_name: str, config_name: str, 
                             api_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Save API configuration to database - USING ORGANIZATION NAME ONLY
        """
        result = {
            'success': False,
            'config_id': None,
            'errors': []
        }

        try:
            
            if not _validate_organization_exists(organization_name):
                result['errors'].append(f"Organization '{organization_name}' not found.")
                return result

            org_id = _get_organization_id(organization_name)  # Internal use only

            
            if not api_config.get('url'):
                result['errors'].append('URL is required')
                return result

            with db.get_connection() as conn:
                with conn.cursor() as cursor:
                    
                    cursor.execute("""
                        SELECT id FROM public.api_configurations 
                        WHERE organization_id = %s AND name = %s
                    """, (org_id, config_name))
                    
                    existing_config = cursor.fetchone()
                    
                    if existing_config:
                        
                        cursor.execute("""
                            UPDATE public.api_configurations 
                            SET url = %s, method = %s, auth_type = %s, auth_token = %s,
                                field_mapping = %s, data_path = %s, custom_headers = %s,
                                request_params = %s, request_body = %s, description = %s,
                                is_active = %s, updated_at = CURRENT_TIMESTAMP
                            WHERE id = %s
                            RETURNING id
                        """, (
                            api_config.get('url'),
                            api_config.get('method', 'GET'),
                            api_config.get('auth_type'),
                            api_config.get('auth_token'),
                            json.dumps(api_config.get('field_mapping', {})) if api_config.get('field_mapping') else None,
                            api_config.get('data_path'),
                            json.dumps(api_config.get('custom_headers', {})) if api_config.get('custom_headers') else None,
                            json.dumps(api_config.get('params', {})) if api_config.get('params') else None,
                            json.dumps(api_config.get('body', {})) if api_config.get('body') else None,
                            api_config.get('description'),
                            api_config.get('is_active', True),
                            existing_config[0]
                        ))
                    else:
                        
                        cursor.execute("""
                            INSERT INTO public.api_configurations (
                                id, organization_id, name, url, method, auth_type, auth_token,
                                field_mapping, data_path, custom_headers, request_params,
                                request_body, description, is_active
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            RETURNING id
                        """, (
                            str(uuid.uuid4()),
                            org_id,  
                            config_name,
                            api_config.get('url'),
                            api_config.get('method', 'GET'),
                            api_config.get('auth_type'),
                            api_config.get('auth_token'),
                            json.dumps(api_config.get('field_mapping', {})) if api_config.get('field_mapping') else None,
                            api_config.get('data_path'),
                            json.dumps(api_config.get('custom_headers', {})) if api_config.get('custom_headers') else None,
                            json.dumps(api_config.get('params', {})) if api_config.get('params') else None,
                            json.dumps(api_config.get('body', {})) if api_config.get('body') else None,
                            api_config.get('description'),
                            api_config.get('is_active', True)
                        ))

                    config_id = cursor.fetchone()[0]
                    conn.commit()
                    
                    result['success'] = True
                    result['config_id'] = config_id

        except Exception as e:
            result['errors'].append(f"Database error: {str(e)}")
            print(f"Error saving API configuration: {e}")

        return result

    def load_api_configuration(self, organization_name: str, config_name: str) -> Optional[Dict[str, Any]]:
        """Load saved API configuration from database - USING ORGANIZATION NAME ONLY"""
        try:
            org_id = _get_organization_id(organization_name)  # Internal use only
            if not org_id:
                return None

            with db.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        SELECT url, method, auth_type, auth_token, field_mapping, data_path,
                               custom_headers, request_params, request_body, description, is_active
                        FROM public.api_configurations 
                        WHERE organization_id = %s AND name = %s AND is_active = true
                    """, (org_id, config_name))
                    
                    result = cursor.fetchone()
                    if result:
                        config = {
                            'organization_name': organization_name,  # Returns name, not ID
                            'url': result[0],
                            'method': result[1],
                            'auth_type': result[2],
                            'auth_token': result[3],
                            'field_mapping': json.loads(result[4]) if result[4] else {},
                            'data_path': result[5],
                            'custom_headers': json.loads(result[6]) if result[6] else {},
                            'params': json.loads(result[7]) if result[7] else {},
                            'body': json.loads(result[8]) if result[8] else {},
                            'description': result[9],
                            'is_active': result[10]
                        }
                        return config
            return None
        except Exception as e:
            print(f"Error loading API configuration: {e}")
            return None

    def list_api_configurations(self, organization_name: str) -> List[Dict[str, Any]]:
        """List all API configurations for an organization - USING ORGANIZATION NAME ONLY"""
        try:
            org_id = _get_organization_id(organization_name)  # Internal use only
            if not org_id:
                return []

            with db.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        SELECT name, url, method, auth_type, data_path, description, 
                               is_active, created_at, updated_at
                        FROM public.api_configurations 
                        WHERE organization_id = %s
                        ORDER BY name
                    """, (org_id,))
                    
                    configurations = []
                    for row in cursor.fetchall():
                        config = {
                            'organization_name': organization_name,  # Returns name, not ID
                            'name': row[0],
                            'url': row[1],
                            'method': row[2],
                            'auth_type': row[3],
                            'data_path': row[4],
                            'description': row[5],
                            'is_active': row[6],
                            'created_at': row[7],
                            'updated_at': row[8]
                        }
                        configurations.append(config)
                    
                    return configurations
        except Exception as e:
            print(f"Error listing API configurations: {e}")
            return []

    def delete_api_configuration(self, organization_name: str, config_name: str) -> bool:
        """Soft delete an API configuration - USING ORGANIZATION NAME ONLY"""
        try:
            org_id = _get_organization_id(organization_name)  # Internal use only
            if not org_id:
                return False

            with db.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        UPDATE public.api_configurations 
                        SET is_active = false, updated_at = CURRENT_TIMESTAMP
                        WHERE organization_id = %s AND name = %s
                    """, (org_id, config_name))
                    
                    conn.commit()
                    return cursor.rowcount > 0
        except Exception as e:
            print(f"Error deleting API configuration: {e}")
            return False


user_import_service = UserImportService()


def import_users_from_spreadsheet_enhanced(file_path: str, organization_name: str) -> Dict[str, Any]:
    """Enhanced version with better reporting"""
    return user_import_service.import_users_from_spreadsheet_enhanced(file_path, organization_name)

def import_users_from_api_enhanced(config: Dict[str, Any], auto_detect: bool = False) -> Dict[str, Any]:
    """Enhanced version with auto-detection"""
    return user_import_service.import_users_from_api_enhanced(config, auto_detect)

def analyze_api_structure(config: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze API response structure"""
    return user_import_service.analyze_api_structure(config)

def save_api_configuration(organization_name: str, config_name: str, 
                         api_config: Dict[str, Any]) -> Dict[str, Any]:
    """Save API configuration with detailed result"""
    return user_import_service.save_api_configuration(organization_name, config_name, api_config)

def load_api_configuration(organization_name: str, config_name: str) -> Optional[Dict[str, Any]]:
    """Load API configuration"""
    return user_import_service.load_api_configuration(organization_name, config_name)

def list_api_configurations(organization_name: str) -> List[Dict[str, Any]]:
    """List all configurations for an organization"""
    return user_import_service.list_api_configurations(organization_name)

def delete_api_configuration(organization_name: str, config_name: str) -> bool:
    """Delete API configuration"""
    return user_import_service.delete_api_configuration(organization_name, config_name)

def validate_organization_exists(organization_name: str) -> bool:
    """Public function to validate organization without exposing ID"""
    return _validate_organization_exists(organization_name)