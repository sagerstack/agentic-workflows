import pytest
from abc import ABC, abstractmethod

# Define a simple interface and its implementation for testing
class IService(ABC):
    @abstractmethod
    def do_something(self) -> str:
        pass

class ConcreteService(IService):
    def do_something(self) -> str:
        return "Something done"

# Placeholder for the actual Container class (will be implemented in src/workflow_engine/container.py)
from workflow_engine.container import Container

class TestContainer:
    def test_container_can_register_and_resolve_singleton(self):
        """
        Tests that the container can register a service as a singleton and resolve it.
        """
        # Arrange
        container = Container() # This will fail because Container is not defined yet
        container.register(IService, ConcreteService, scope="singleton")

        # Act
        service1 = container.resolve(IService)
        service2 = container.resolve(IService)

        # Assert
        assert isinstance(service1, ConcreteService)
        assert service1 is service2 # Should be the same instance for singleton
        assert service1.do_something() == "Something done"

    def test_container_can_register_and_resolve_transient(self):
        """
        Tests that the container can register a service as transient and resolve new instances.
        """
        # Arrange
        container = Container() # This will fail because Container is not defined yet
        container.register(IService, ConcreteService, scope="transient")

        # Act
        service1 = container.resolve(IService)
        service2 = container.resolve(IService)

        # Assert
        assert isinstance(service1, ConcreteService)
        assert service1 is not service2 # Should be different instances for transient
        assert service1.do_something() == "Something done"

    def test_container_raises_error_for_unregistered_service(self):
        """
        Tests that resolving an unregistered service raises an error.
        """
        # Arrange
        container = Container() # This will fail because Container is not defined yet

        # Act & Assert
        with pytest.raises(ValueError, match="Service IService not registered"):
            container.resolve(IService)

    def test_container_raises_error_for_invalid_scope(self):
        """
        Tests that registering with an invalid scope raises an error.
        """
        # Arrange
        container = Container() # This will fail because Container is not defined yet

        # Act & Assert
        with pytest.raises(ValueError, match="Invalid scope: invalid_scope"):
            container.register(IService, ConcreteService, scope="invalid_scope")
