document.getElementById('start').addEventListener('click', () => {
    chrome.runtime.sendMessage({ type: 'START_AUTOMATION' });
  });
  
  document.getElementById('stop').addEventListener('click', () => {
    chrome.runtime.sendMessage({ type: 'STOP_AUTOMATION' });
  });
  