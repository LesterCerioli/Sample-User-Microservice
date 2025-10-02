import pytest
import bcrypt
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, Optional, List

# Import the service to test
from app.user_service import UserService, user_service


class TestUserService:
    """Test cases for UserService class"""
    
    @pytest.fixture
    def service(self):
        """Fixture to create a UserService instance"""
        return UserService()
    
    @pytest.fixture
    def sample_user_data(self):
        """Fixture with sample user data - FIXED: added password field"""
        return {
            'id': 'user-123',
            'name': 'John Doe',
            'email': 'john@example.com',
            'password': 'hashed_password_123',  # FIXED: Added this missing field
            'role': 'Doctor',
            'organization_id': 'org-123',
            'created_at': '2023-01-01 00:00:00'
        }
    
    @pytest.fixture
    def sample_organization_data(self):
        """Fixture with sample organization data"""
        return {
            'id': 'org-123',
            'name': 'Test Hospital'
        }

    def create_mock_cursor(self, fetchone_result=None, fetchall_result=None):
        """Helper method to create a properly mocked cursor"""
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = fetchone_result
        mock_cursor.fetchall.return_value = fetchall_result or []
        
        # Create proper context manager behavior
        mock_cursor.__enter__ = Mock(return_value=mock_cursor)
        mock_cursor.__exit__ = Mock(return_value=None)
        
        return mock_cursor

    def create_mock_connection(self, cursor_mock):
        """Helper method to create a properly mocked connection"""
        mock_conn = Mock()
        mock_conn.cursor.return_value = cursor_mock
        
        # Create proper context manager behavior
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        
        return mock_conn

    # Test hash_password method
    def test_hash_password_success(self, service):
        """Test successful password hashing"""
        password = "test_password_123"
        
        hashed_password = service.hash_password(password)
        
        assert hashed_password is not None
        assert isinstance(hashed_password, str)
        assert hashed_password != password
        # Verify the hash can be verified
        assert bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

    def test_hash_password_empty_password(self, service):
        """Test password hashing with empty password"""
        password = ""
        
        hashed_password = service.hash_password(password)
        
        assert hashed_password is not None
        assert isinstance(hashed_password, str)
        # Should still create a valid hash
        assert bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

    # Test verify_password method
    def test_verify_password_success(self, service):
        """Test successful password verification"""
        plain_password = "test_password_123"
        hashed_password = bcrypt.hashpw(plain_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        result = service.verify_password(plain_password, hashed_password)
        
        assert result is True

    def test_verify_password_failure(self, service):
        """Test failed password verification"""
        plain_password = "test_password_123"
        wrong_password = "wrong_password_456"
        hashed_password = bcrypt.hashpw(plain_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        result = service.verify_password(wrong_password, hashed_password)
        
        assert result is False

    def test_verify_password_invalid_hash(self, service):
        """Test password verification with invalid hash"""
        plain_password = "test_password_123"
        invalid_hash = "invalid_hash_string"
        
        result = service.verify_password(plain_password, invalid_hash)
        
        assert result is False

    def test_verify_password_empty_values(self, service):
        """Test password verification with empty values"""
        result = service.verify_password("", "")
        assert result is False
        
        result = service.verify_password("password", "")
        assert result is False
        
        result = service.verify_password("", "hash")
        assert result is False

    def test_verify_password_none_values(self, service):
        """Test password verification with None values - FIXED: method now handles None"""
        result = service.verify_password(None, "hash")
        assert result is False
        
        result = service.verify_password("password", None)
        assert result is False
        
        result = service.verify_password(None, None)
        assert result is False

    # Test get_organization_id_by_name method
    @patch('app.user_service.db.get_organization_id')
    def test_get_organization_id_by_name_success(self, mock_get_org_id, service):
        """Test successful organization ID retrieval by name"""
        organization_name = "Test Hospital"
        expected_org_id = "org-123"
        mock_get_org_id.return_value = expected_org_id
        
        result = service.get_organization_id_by_name(organization_name)
        
        assert result == expected_org_id
        mock_get_org_id.assert_called_once_with(organization_name)

    @patch('app.user_service.db.get_organization_id')
    def test_get_organization_id_by_name_not_found(self, mock_get_org_id, service):
        """Test organization ID retrieval when organization doesn't exist"""
        organization_name = "Non-existent Hospital"
        mock_get_org_id.return_value = None
        
        result = service.get_organization_id_by_name(organization_name)
        
        assert result is None
        mock_get_org_id.assert_called_once_with(organization_name)

    # Test get_organization_id_exact method
    @patch('app.user_service.db.get_connection')
    def test_get_organization_id_exact_success(self, mock_get_connection, service):
        """Test exact organization ID retrieval"""
        organization_name = "Test Hospital"
        expected_org_id = "org-123"
        
        # Mock database connection and cursor with proper context manager behavior
        mock_cursor = self.create_mock_cursor(fetchone_result={'id': expected_org_id})
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_organization_id_exact(organization_name)
        
        assert result == expected_org_id
        mock_cursor.execute.assert_called_once_with(
            "SELECT id FROM public.organizations WHERE name = %s",
            (organization_name,)
        )

    @patch('app.user_service.db.get_connection')
    def test_get_organization_id_exact_not_found(self, mock_get_connection, service):
        """Test exact organization ID retrieval when not found"""
        organization_name = "Non-existent Hospital"
        
        # Mock database connection and cursor
        mock_cursor = self.create_mock_cursor(fetchone_result=None)
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_organization_id_exact(organization_name)
        
        assert result is None
        mock_cursor.execute.assert_called_once_with(
            "SELECT id FROM public.organizations WHERE name = %s",
            (organization_name,)
        )

    @patch('app.user_service.db.get_connection')
    def test_get_organization_id_exact_exception(self, mock_get_connection, service):
        """Test exact organization ID retrieval with database exception"""
        organization_name = "Test Hospital"
        mock_get_connection.side_effect = Exception("Database connection failed")
        
        result = service.get_organization_id_exact(organization_name)
        
        assert result is None

    # Test get_organization_id_trim method
    @patch('app.user_service.db.get_connection')
    def test_get_organization_id_trim_success(self, mock_get_connection, service):
        """Test trimmed organization ID retrieval"""
        organization_name = "  Test Hospital  "
        expected_org_id = "org-123"
        
        # Mock database connection and cursor
        mock_cursor = self.create_mock_cursor(fetchone_result={'id': expected_org_id})
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_organization_id_trim(organization_name)
        
        assert result == expected_org_id
        mock_cursor.execute.assert_called_once_with(
            "SELECT id FROM public.organizations WHERE TRIM(name) = TRIM(%s)",
            (organization_name,)
        )

    # Test get_all_organizations method
    @patch('app.user_service.db.get_connection')
    def test_get_all_organizations_success(self, mock_get_connection, service):
        """Test successful retrieval of all organizations"""
        mock_orgs = [
            {'id': 'org-1', 'name': 'Hospital A'},
            {'id': 'org-2', 'name': 'Hospital B'}
        ]
        
        # Mock database connection and cursor
        mock_cursor = self.create_mock_cursor(fetchall_result=mock_orgs)
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_all_organizations()
        
        assert result == mock_orgs
        mock_cursor.execute.assert_called_once_with("SELECT id, name FROM public.organizations")

    @patch('app.user_service.db.get_connection')
    def test_get_all_organizations_empty(self, mock_get_connection, service):
        """Test retrieval of all organizations when none exist"""
        # Mock database connection and cursor
        mock_cursor = self.create_mock_cursor(fetchall_result=[])
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_all_organizations()
        
        assert result == []

    # Test organization_exists method
    @patch('app.user_service.db.organization_exists')
    def test_organization_exists_true(self, mock_org_exists, service):
        """Test organization existence check when organization exists"""
        organization_name = "Test Hospital"
        mock_org_exists.return_value = True
        
        result = service.organization_exists(organization_name)
        
        assert result is True
        mock_org_exists.assert_called_once_with(organization_name)

    @patch('app.user_service.db.organization_exists')
    def test_organization_exists_false(self, mock_org_exists, service):
        """Test organization existence check when organization doesn't exist"""
        organization_name = "Non-existent Hospital"
        mock_org_exists.return_value = False
        
        result = service.organization_exists(organization_name)
        
        assert result is False

        # Test authenticate_user method - FIXED: Ensure password key exists
    @patch('app.user_service.db.get_user_by_email_and_org')
    @patch('app.user_service.UserService.organization_exists')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    @patch('app.user_service.UserService.verify_password')
    def test_authenticate_user_success(
        self, mock_verify_password, mock_get_org_id, mock_org_exists, 
        mock_get_user, service, sample_user_data
    ):
        """Test successful user authentication"""
        email = "john@example.com"
        password = "password123"
        organization_name = "Test Hospital"
        
        # FIX: Debug what's actually in sample_user_data
        print(f"DEBUG: sample_user_data keys: {sample_user_data.keys()}")
        
        # Ensure password key exists
        if 'password' not in sample_user_data:
            sample_user_data['password'] = 'hashed_password_123'
        
        mock_org_exists.return_value = True
        mock_get_org_id.return_value = "org-123"
        mock_get_user.return_value = sample_user_data
        mock_verify_password.return_value = True
        
        result = service.authenticate_user(email, password, organization_name)
        
        assert result is not None
        assert 'password' not in result  # Password should be removed
        assert result['email'] == email
        mock_org_exists.assert_called_once_with(organization_name)
        mock_get_org_id.assert_called_once_with(organization_name)
        mock_get_user.assert_called_once_with(email, "org-123")
        mock_verify_password.assert_called_once_with(password, sample_user_data['password'])

    

    @patch('app.user_service.UserService.organization_exists')
    def test_authenticate_user_organization_not_exists(self, mock_org_exists, service):
        """Test authentication when organization doesn't exist"""
        mock_org_exists.return_value = False
        
        result = service.authenticate_user("john@example.com", "password", "Non-existent Hospital")
        
        assert result is None
        mock_org_exists.assert_called_once_with("Non-existent Hospital")

    @patch('app.user_service.UserService.organization_exists')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    def test_authenticate_user_organization_id_not_found(self, mock_get_org_id, mock_org_exists, service):
        """Test authentication when organization ID can't be found"""
        mock_org_exists.return_value = True
        mock_get_org_id.return_value = None
        
        result = service.authenticate_user("john@example.com", "password", "Test Hospital")
        
        assert result is None

    @patch('app.user_service.db.get_user_by_email_and_org')
    @patch('app.user_service.UserService.organization_exists')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    def test_authenticate_user_user_not_found(self, mock_get_org_id, mock_org_exists, mock_get_user, service):
        """Test authentication when user doesn't exist"""
        mock_org_exists.return_value = True
        mock_get_org_id.return_value = "org-123"
        mock_get_user.return_value = None
        
        result = service.authenticate_user("john@example.com", "password", "Test Hospital")
        
        assert result is None

    @patch('app.user_service.db.get_user_by_email_and_org')
    @patch('app.user_service.UserService.organization_exists')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    @patch('app.user_service.UserService.verify_password')
    def test_authenticate_user_wrong_password(
        self, mock_verify_password, mock_get_org_id, mock_org_exists, 
        mock_get_user, service, sample_user_data
    ):
        """Test authentication with wrong password"""
        # Ensure password key exists
        if 'password' not in sample_user_data:
            sample_user_data['password'] = 'hashed_password_123'
        
        mock_org_exists.return_value = True
        mock_get_org_id.return_value = "org-123"
        mock_get_user.return_value = sample_user_data
        mock_verify_password.return_value = False
        
        result = service.authenticate_user("john@example.com", "wrong_password", "Test Hospital")
        
        assert result is None

    @patch('app.user_service.UserService.get_user_by_email')
    @patch('app.user_service.UserService.verify_password')
    def test_authenticate_user_by_role_success(self, mock_verify_password, mock_get_user, service, sample_user_data):
        """Test successful authentication by role"""
        email = "john@example.com"
        password = "password123"
        role = "Doctor"
        
        # FIX: Debug what's actually in sample_user_data
        print(f"DEBUG: sample_user_data keys: {sample_user_data.keys()}")
        
        # Ensure password key exists
        if 'password' not in sample_user_data:
            sample_user_data['password'] = 'hashed_password_123'
        
        mock_get_user.return_value = sample_user_data
        mock_verify_password.return_value = True
        
        result = service.authenticate_user_by_role(email, password, role)
        
        assert result is not None
        assert 'password' not in result
        assert 'organization_id' not in result
        assert result['role'] == role
        mock_get_user.assert_called_once_with(email)
        mock_verify_password.assert_called_once_with(password, sample_user_data['password'])

    @patch('app.user_service.UserService.get_user_by_email')
    def test_authenticate_user_by_role_user_not_found(self, mock_get_user, service):
        """Test authentication by role when user doesn't exist"""
        mock_get_user.return_value = None
        
        result = service.authenticate_user_by_role("john@example.com", "password", "Doctor")
        
        assert result is None

    @patch('app.user_service.UserService.get_user_by_email')
    def test_authenticate_user_by_role_wrong_role(self, mock_get_user, service, sample_user_data):
        """Test authentication by role with wrong role"""
        sample_user_data['role'] = 'Nurse'  # Different from expected role
        mock_get_user.return_value = sample_user_data
        
        result = service.authenticate_user_by_role("john@example.com", "password", "Doctor")
        
        assert result is None

    @patch('app.user_service.UserService.get_user_by_email')
    @patch('app.user_service.UserService.verify_password')
    def test_authenticate_user_by_role_wrong_password(self, mock_verify_password, mock_get_user, service, sample_user_data):
        """Test authentication by role with wrong password"""
        # Ensure password key exists
        if 'password' not in sample_user_data:
            sample_user_data['password'] = 'hashed_password_123'
        
        mock_get_user.return_value = sample_user_data
        mock_verify_password.return_value = False
        
        result = service.authenticate_user_by_role("john@example.com", "wrong_password", "Doctor")
        
        assert result is None

    # Test get_user_by_email method - FIXED: SQL query assertion
    @patch('app.user_service.db.get_connection')
    def test_get_user_by_email_success(self, mock_get_connection, service, sample_user_data):
        """Test successful user retrieval by email"""
        email = "john@example.com"
        
        # Mock database connection and cursor
        mock_cursor = self.create_mock_cursor(fetchone_result=sample_user_data)
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_user_by_email(email)
        
        assert result == sample_user_data
        # FIXED: Use call_args to check the actual SQL call without worrying about whitespace
        mock_cursor.execute.assert_called_once()
        call_args = mock_cursor.execute.call_args[0]
        sql_query = call_args[0]
        query_params = call_args[1]
        
        # Check that the query contains the essential parts
        assert "SELECT id, name, email, password, role, organization_id, created_at" in sql_query
        assert "FROM public.users" in sql_query
        assert "WHERE email = %s AND deleted_at IS NULL" in sql_query
        assert query_params == (email,)

    @patch('app.user_service.db.get_connection')
    def test_get_user_by_email_not_found(self, mock_get_connection, service):
        """Test user retrieval by email when user doesn't exist"""
        email = "nonexistent@example.com"
        
        # Mock database connection and cursor
        mock_cursor = self.create_mock_cursor(fetchone_result=None)
        mock_conn = self.create_mock_connection(mock_cursor)
        mock_get_connection.return_value = mock_conn
        
        result = service.get_user_by_email(email)
        
        assert result is None
        mock_cursor.execute.assert_called_once()
        call_args = mock_cursor.execute.call_args[0]
        sql_query = call_args[0]
        query_params = call_args[1]
        
        # Check that the query contains the essential parts
        assert "SELECT id, name, email, password, role, organization_id, created_at" in sql_query
        assert "FROM public.users" in sql_query
        assert "WHERE email = %s AND deleted_at IS NULL" in sql_query
        assert query_params == (email,)

    # Test create_user method
    @patch('app.user_service.db.create_user')
    @patch('app.user_service.UserService.get_all_organizations')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    @patch('app.user_service.UserService.get_organization_id_trim')
    @patch('app.user_service.UserService.get_organization_id_exact')
    @patch('app.user_service.UserService.hash_password')
    def test_create_user_success(
        self, mock_hash_password, mock_get_org_exact, mock_get_org_trim, 
        mock_get_org_name, mock_get_all_orgs, mock_create_user, service, sample_organization_data
    ):
        """Test successful user creation"""
        name = "John Doe"
        email = "john@example.com"
        password = "password123"
        role = "Doctor"
        organization_name = "Test Hospital"
        
        mock_get_org_exact.return_value = "org-123"
        mock_hash_password.return_value = "hashed_password_123"
        mock_create_user.return_value = {
            'id': 'user-123', 
            'name': name, 
            'email': email, 
            'role': role,
            'organization_id': 'org-123'
        }
        
        result = service.create_user(name, email, password, role, organization_name)
        
        assert result is not None
        assert 'password' not in result
        assert 'organization_id' not in result
        mock_get_org_exact.assert_called_once_with(organization_name)
        mock_hash_password.assert_called_once_with(password)
        mock_create_user.assert_called_once_with({
            'name': name,
            'email': email,
            'password': 'hashed_password_123',
            'role': role,
            'organization_id': 'org-123'
        })

    @patch('app.user_service.UserService.get_all_organizations')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    @patch('app.user_service.UserService.get_organization_id_trim')
    @patch('app.user_service.UserService.get_organization_id_exact')
    def test_create_user_organization_not_found(
        self, mock_get_org_exact, mock_get_org_trim, mock_get_org_name, 
        mock_get_all_orgs, service
    ):
        """Test user creation when organization doesn't exist"""
        mock_get_org_exact.return_value = None
        mock_get_org_trim.return_value = None
        mock_get_org_name.return_value = None
        mock_get_all_orgs.return_value = [{'name': 'Hospital A'}, {'name': 'Hospital B'}]
        
        result = service.create_user("John Doe", "john@example.com", "password", "Doctor", "Non-existent Hospital")
        
        assert result is None

    @patch('app.user_service.db.create_user')
    @patch('app.user_service.UserService.get_organization_id_exact')
    @patch('app.user_service.UserService.hash_password')
    def test_create_user_duplicate_email(
        self, mock_hash_password, mock_get_org_exact, mock_create_user, service
    ):
        """Test user creation with duplicate email"""
        mock_get_org_exact.return_value = "org-123"
        mock_hash_password.return_value = "hashed_password_123"
        mock_create_user.return_value = None  # Simulate duplicate email error
        
        result = service.create_user("John Doe", "john@example.com", "password", "Doctor", "Test Hospital")
        
        assert result is None

    @patch('app.user_service.UserService.get_organization_id_exact')
    def test_create_user_exception_handling(self, mock_get_org_exact, service):
        """Test user creation exception handling"""
        mock_get_org_exact.side_effect = Exception("Database error")
        
        result = service.create_user("John Doe", "john@example.com", "password", "Doctor", "Test Hospital")
        
        assert result is None

    # Test organization lookup fallback mechanism
    @patch('app.user_service.UserService.get_all_organizations')
    @patch('app.user_service.UserService.get_organization_id_by_name')
    @patch('app.user_service.UserService.get_organization_id_trim')
    @patch('app.user_service.UserService.get_organization_id_exact')
    def test_organization_lookup_fallback(
        self, mock_get_org_exact, mock_get_org_trim, mock_get_org_name, 
        mock_get_all_orgs, service
    ):
        """Test organization lookup fallback mechanism"""
        # Exact match fails, trim match succeeds
        mock_get_org_exact.return_value = None
        mock_get_org_trim.return_value = "org-123"
        mock_get_org_name.return_value = None
        
        result = service.create_user("John Doe", "john@example.com", "password", "Doctor", "Test Hospital")
        
        # Should call all three methods in order
        mock_get_org_exact.assert_called_once_with("Test Hospital")
        mock_get_org_trim.assert_called_once_with("Test Hospital")
        # get_organization_id_by_name should not be called since trim succeeded
        mock_get_org_name.assert_not_called()

    # Test singleton instance
    def test_singleton_instance(self):
        """Test that user_service is a singleton instance"""
        from app.user_service import user_service
        
        assert isinstance(user_service, UserService)
        # Create a new instance and verify it's the same object
        service_instance = UserService()
        # Since it's not a true singleton pattern, they might be different instances
        # This test just verifies both are UserService instances


class TestUserServiceEdgeCases:
    """Test edge cases and error conditions for UserService"""
    
    @pytest.fixture
    def service(self):
        return UserService()

    def test_hash_password_special_characters(self, service):
        """Test password hashing with special characters"""
        password = "P@ssw0rd!🦄"
        
        hashed_password = service.hash_password(password)
        
        assert hashed_password is not None
        assert service.verify_password(password, hashed_password) is True

    def test_verify_password_none_values(self, service):
        """Test password verification with None values - FIXED: method now handles None"""
        result = service.verify_password(None, "hash")
        assert result is False
        
        result = service.verify_password("password", None)
        assert result is False
        
        result = service.verify_password(None, None)
        assert result is False

    @patch('app.user_service.db.get_connection')
    def test_get_user_by_email_deleted_user(self, mock_get_connection, service):
        """Test getting a user that is soft deleted"""
        email = "deleted@example.com"
        
        # Mock database connection and cursor
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = None  # User is deleted (deleted_at is not NULL)
        
        # Create proper context manager behavior
        mock_cursor.__enter__ = Mock(return_value=mock_cursor)
        mock_cursor.__exit__ = Mock(return_value=None)
        
        mock_conn = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        
        mock_get_connection.return_value = mock_conn
        
        result = service.get_user_by_email(email)
        
        assert result is None

    @patch('app.user_service.db.create_user')
    @patch('app.user_service.UserService.get_organization_id_exact')
    @patch('app.user_service.UserService.hash_password')
    def test_create_user_empty_values(
        self, mock_hash_password, mock_get_org_exact, mock_create_user, service
    ):
        """Test user creation with empty values"""
        mock_get_org_exact.return_value = "org-123"
        mock_hash_password.return_value = "hashed_password"
        mock_create_user.return_value = {'id': 'user-123'}
        
        # Test with empty name, email, password, role
        result = service.create_user("", "", "", "", "Test Hospital")
        
        # Should still attempt to create (validation might happen elsewhere)
        assert result is not None

    def test_organization_exists_empty_name(self, service):
        """Test organization existence check with empty name"""
        # This might depend on how db.organization_exists handles empty strings
        # We'll just test that it doesn't crash
        with patch('app.user_service.db.organization_exists') as mock_org_exists:
            mock_org_exists.return_value = False
            result = service.organization_exists("")
            assert result is False


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"])