# plugins/base_plugin.py
"""
Base plugin template for consistent plugin structure
"""

class BasePlugin:
    """Base class for all plugins"""
    
    def __init__(self, bot=None):
        self.name = "BasePlugin"
        self.version = "1.0"
        self.description = "Base plugin template"
        self.commands = []  # List of commands: (level, command, function, args, description)
        self.bot = bot
    
    def setup(self):
        """Setup plugin - must be implemented by subclasses"""
        if self.bot is None:
            raise ValueError("Bot instance is required for setup")
        return {
            "name": self.name,
            "version": self.version, 
            "description": self.description,
            "commands": self.commands
        }
    
    def register_command(self, level, command, function, args=0, description=""):
        """Register a command with the bot"""
        self.commands.append((level, command, function, args, description))