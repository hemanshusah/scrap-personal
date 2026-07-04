chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === 'START_AUTOMATION') {
      console.log('Automation started');
      // Implement connection logic here
    }
  
    if (message.type === 'STOP_AUTOMATION') {
      console.log('Automation stopped');
      // Implement stop logic here
    }
  });
  