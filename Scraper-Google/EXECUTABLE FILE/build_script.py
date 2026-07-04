# build_script.py
import PyInstaller.__main__
import os
import subprocess
import sys

def create_executable():
    # Create the icon
    subprocess.run([sys.executable, "create_icon.py"])
    
    # Define PyInstaller arguments
    args = [
        'company_scraper.py',
        '--name=DazuScraper',
        '--windowed',
        '--onedir',
        '--icon=CompanyScraper.icns',
        '--clean',
        # Required packages
        '--hidden-import=pandas',
        '--hidden-import=openpyxl',
        '--hidden-import=requests',
        '--hidden-import=bs4',
        '--hidden-import=selenium',
        '--hidden-import=chromedriver_autoinstaller',
        '--hidden-import=concurrent.futures',
        '--hidden-import=tkinter',
        '--hidden-import=tkinter.ttk',
        '--hidden-import=tkinter.filedialog',
        '--hidden-import=PIL',
        '--hidden-import=shutil',
        '--collect-data=selenium',
        '--collect-data=chromedriver_autoinstaller',
        # Data files
        '--add-data=scraper_logs:.',
        '--add-data=autosaves:.',
        # macOS specific
        '--target-architecture=arm64',
        '--osx-bundle-identifier=com.dazu.scraper.app',
        '--runtime-tmpdir=.',
        # Additional options
        '--noconsole',
        '--noconfirm',
    ]
    
    try:
        PyInstaller.__main__.run(args)
        print("Build completed successfully!")
    except Exception as e:
        print(f"Build failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    create_executable()