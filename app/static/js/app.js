class Chatbox {
  constructor() {
    this.args = {
      openButton: document.querySelector('.chatbox__button'),
      chatBox: document.querySelector('.chatbox__support'),
      sendButton: document.querySelector('.send__button'),
      inputField: document.querySelector('.chatbox__input')
    };
    this.state = false;
    this.messages = [];
    this.reportIssueFlow = false;
    this.registrationFlow = false;
    this.reportData = {};
    this.newTenantData = {};
  }

  display() {
    const { openButton, chatBox, sendButton, inputField } = this.args;
    if (openButton) openButton.addEventListener('click', () => this.toggleState(chatBox));
    if (sendButton) sendButton.addEventListener('click', () => this.onSendButton(chatBox));
    if (inputField) {
      inputField.addEventListener("keyup", ({ key }) => { if (key === "Enter") this.onSendButton(chatBox); });
    }
  }

  toggleState(chatbox) {
    this.state = !this.state;
    chatbox.classList.toggle('chatbox--active', this.state);
    if (this.state) this.onOpen();
  }

  onOpen() {
    this.addMessage("Housing Association", "Hello! How can I assist you today?");
  }

  onSendButton(chatbox) {
    const textField = this.args.inputField;
    let message = textField.value.trim();
    if (!message) return;
    message = message.toLowerCase();
    this.addMessage("User", message);
    textField.value = '';
    this.sendMessage(message);
  }

  sendMessage(message) {
    fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message })
    })
      .then(response => response.json())
      .then(data => {
        this.addMessage("Housing Association", data.response);
        if (data.options && Array.isArray(data.options)) {
          data.options.forEach(opt => {
            if (opt.action === "upload_photo") {
              this.addUploadButton();
            }
          });
        }
      })
      .catch(() => {
        this.addMessage("Housing Association", "Sorry, there was an error processing your request.");
      });
  }

  // --- Photo Upload ---
  addUploadButton() {
    if (!document.getElementById('upload-photo-button')) {
      const uploadButton = document.createElement('button');
      uploadButton.id = 'upload-photo-button';
      uploadButton.innerText = 'Upload Photo';
      uploadButton.classList.add('action-btn');
      uploadButton.style.display = 'inline-block';
      uploadButton.onclick = () => {
        const fileInput = document.getElementById('image-upload-input');
        if (fileInput) fileInput.click();
      };
      const chatFooter = document.querySelector('.chatbox__footer');
      if (chatFooter) chatFooter.appendChild(uploadButton);
    }
  }

  // Ratings
  addRatingButtons(messageDiv) {
    if (messageDiv.querySelector('.rating-container')) return;

    const container = document.createElement('div');
    container.className = 'rating-container';

    const text = document.createElement('div');
    text.className = 'rating-text';
    text.textContent = 'Was this response helpful?';
    container.appendChild(text);

    const btns = document.createElement('div');
    btns.className = 'rating-buttons';

    const up = document.createElement('button');
    up.className = 'rating-btn thumbs-up';
    up.innerHTML = '👍';
    up.onclick = () => this.submitRating(messageDiv, 1);

    const down = document.createElement('button');
    down.className = 'rating-btn thumbs-down';
    down.innerHTML = '👎';
    down.onclick = () => this.submitRating(messageDiv, 0);

    btns.appendChild(up);
    btns.appendChild(down);
    container.appendChild(btns);
    messageDiv.appendChild(container);
  }

  submitRating(messageDiv, rating) {
    let messageContent = '';
    if (messageDiv.querySelector('.reports-container')) {
      messageContent = 'Reports listing';
    } else {
      messageContent = messageDiv.textContent.replace('Was this response helpful?', '').trim();
    }

    const payload = {
      message: messageContent,
      rating: rating,
      timestamp: new Date().toISOString()
    };

    fetch('/api/submit_rating', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          const container = messageDiv.querySelector('.rating-container');
          if (container) {
            container.innerHTML = '<div class="rating-thanks">Thanks for your feedback!</div>';
            setTimeout(() => { container.style.display = 'none'; }, 3000);
          }
        }
      })
      .catch(() => {});
  }

  addMessage(name, message) {
    this.messages.push({ name, message });
    this.updateChatText();
  }

  updateChatText() {
    const chatbox = document.querySelector('.chatbox__support');
    const chatmessage = chatbox.querySelector('.chatbox__messages');
    chatmessage.innerHTML = '';

    const reversed = this.messages.slice().reverse();

    let latestBot = -1;
    for (let i = 0; i < reversed.length; i++) {
      if (reversed[i].name === "Housing Association") { latestBot = i; break; }
    }

    reversed.forEach((item, index) => {
      const el = document.createElement('div');
      if (item.name === "Housing Association") {
        el.className = 'messages__item messages__item--visitor';
        el.innerHTML = item.message; // Render HTML (links, tables)
        if (index === latestBot) this.addRatingButtons(el);
      } else {
        el.className = 'messages__item messages__item--operator';
        el.textContent = item.message;
      }
      chatmessage.appendChild(el);
    });

    chatmessage.scrollTop = chatmessage.scrollHeight;
  }
}

const chatbox = new Chatbox();
chatbox.display();

function sendQuickMessage(message) {
  message = message.trim().toLowerCase();
  chatbox.addMessage("User", message);
  chatbox.sendMessage(message);
}

function uploadImage(event) {
  const file = event.target.files[0];
  if (!file) return;

  const formData = new FormData();
  formData.append('photo', file);

  fetch('/api/upload_issue_image', { method: 'POST', body: formData })
    .then(response => response.json())
    .then(data => {
      if (data.success) {
        chatbox.addMessage("Housing Association", "Image uploaded successfully!");
        chatbox.sendMessage(`photo_uploaded:${data.filename}`);
      } else {
        chatbox.addMessage("Housing Association", "Image upload failed. Please try again.");
      }
    })
    .catch(() => {
      chatbox.addMessage("Housing Association", "Error uploading image. Please try again.");
    });
}
