#!/usr/bin/env python3
"""
Setup script for the Notion and Google Sheets Integration Tools
"""

import os
import shutil
import subprocess
import sys

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 7):
        print("❌ Python 3.7 or higher is required")
        sys.exit(1)
    print(f"✅ Python {sys.version_info.major}.{sys.version_info.minor} detected")

def install_requirements():
    """Install required packages"""
    try:
        print("📦 Installing required packages...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Requirements installed successfully")
    except subprocess.CalledProcessError:
        print("❌ Failed to install requirements")
        print("Please run: pip install -r requirements.txt")
        return False
    return True

def setup_environment_files():
    """Set up environment files from templates"""
    print("🔧 Setting up environment files...")
    
    # Set up .env file
    if not os.path.exists(".env"):
        if os.path.exists("env.example"):
            shutil.copy("env.example", ".env")
            print("✅ Created .env from template")
            print("⚠️  Please edit .env and add your Notion API token")
        else:
            print("⚠️  env.example not found, please create .env manually")
    else:
        print("✅ .env already exists")
    
    # Set up credentials.json
    if not os.path.exists("credentials.json"):
        if os.path.exists("credentials.example"):
            shutil.copy("credentials.example", "credentials.json")
            print("✅ Created credentials.json from template")
            print("⚠️  Please edit credentials.json and add your Google API credentials")
        else:
            print("⚠️  credentials.example not found, please create credentials.json manually")
    else:
        print("✅ credentials.json already exists")

def main():
    """Main setup function"""
    print("🚀 Setting up Notion and Google Sheets Integration Tools")
    print("=" * 55)
    
    check_python_version()
    
    if install_requirements():
        setup_environment_files()
        
        print("\n🎉 Setup complete!")
        print("\nNext steps:")
        print("1. Edit .env and add your Notion API token")
        print("2. Edit credentials.json and add your Google API credentials")
        print("3. Run the scripts:")
        print("   - python GoogleSheetsScraper.py")
        print("   - python NotionDatabaseAutomator.py")
    else:
        print("\n❌ Setup failed. Please check the errors above.")

if __name__ == "__main__":
    main()
