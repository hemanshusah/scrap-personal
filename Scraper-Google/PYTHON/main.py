import asyncio
import logging
import sys
import os
from src.scraper import EnhancedScraper
from src.gui import GUI

def setup_logging():
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(os.path.join(log_dir, "scraper.log")),
            logging.StreamHandler(sys.stdout)
        ]
    )

def main():
    try:
        setup_logging()
        scraper = EnhancedScraper()
        gui = GUI(scraper)
        gui.root.mainloop()
        
    except Exception as e:
        logging.critical(f"Fatal error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()