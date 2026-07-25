let activeChannelId = null;
let isDirectMessage = false;
let isRegisterMode = false;
let currentUser = null;

let lastSentMessageContent = null;
let lastSentMessageTime = 0;

let aiHistory = [
    { author: "Workspace AI", text: "Hello! I am your dedicated AI assistant. I have access to all your workspace knowledge. How can I help you?", time: "Just now" }
];

// --- DOM Elements ---
const authScreen = document.getElementById('auth-screen');
const authForm = document.getElementById('auth-form');
const workspaceScreen = document.getElementById('workspace-screen');
const appScreen = document.getElementById('app-screen');

const authTitle = document.getElementById('auth-title');
const authSubtitle = document.getElementById('auth-subtitle');
const authToggle = document.getElementById('auth-toggle');
const loginBtn = document.getElementById('login-btn');

const workspaceList = document.getElementById('workspace-list');
const createWorkspaceBtn = document.getElementById('create-workspace-btn');
const newWorkspaceName = document.getElementById('new-workspace-name');

const messageList = document.getElementById('message-list');
const messageInput = document.getElementById('message-input');
const sendBtn = document.getElementById('send-btn');
const channelList = document.getElementById('channel-list');
const dmList = document.getElementById('dm-list');
const membersList = document.getElementById('members-list');
const currentChatName = document.getElementById('current-chat-name');
const membersBtn = document.getElementById('members-btn');

// --- Modals ---
const channelModal = document.getElementById('channel-modal');
const dmModal = document.getElementById('dm-modal');
const channelBrowserModal = document.getElementById('channel-browser-modal');

// --- 1. Auth & Registration ---
authToggle.addEventListener('click', () => {
    isRegisterMode = !isRegisterMode;
    const usernameInput = document.getElementById('username-input');
    if (isRegisterMode) {
        authTitle.innerText = "Create an Account";
        authSubtitle.innerText = "Join the enterprise network";
        loginBtn.innerText = "Register";
        authToggle.innerText = "Already have an account? Login";
        usernameInput.style.display = 'block';
    } else {
        authTitle.innerText = "Welcome Back";
        authSubtitle.innerText = "Sign in to your workspace";
        loginBtn.innerText = "Authenticate";
        authToggle.innerText = "Don't have an account? Register";
        usernameInput.style.display = 'none';
    }
});

authForm.addEventListener('submit', async (e) => {
    e.preventDefault(); // FIX: Prevents page reload & Chrome password prompting loop

    const email = document.getElementById('email').value;
    const password = document.getElementById('password').value;
    const usernameInput = document.getElementById('username-input').value;
    const errorDiv = document.getElementById('auth-error');
    
    try {
        let usernameToLogin = email;
        
        if (isRegisterMode) {
            if (!usernameInput) {
                errorDiv.innerText = "Please choose a username";
                return;
            }
            await api.register(email, password, usernameInput);
            usernameToLogin = usernameInput;
        } else {
            usernameToLogin = email; 
        }
        
        await api.login(usernameToLogin, password);
        currentUser = usernameToLogin;
        errorDiv.innerText = "";
        
        // Hide Auth, Show Workspace Hub
        authScreen.classList.remove('active');
        workspaceScreen.style.display = 'flex';
        
        // Update Logged in as badge
        document.getElementById('current-user-badge').innerText = `👤 Logged in as: ${currentUser}`;
        
        loadWorkspaces();
    } catch (error) {
        errorDiv.innerText = error.message || "Invalid credentials";
    }
});

// --- 2. Workspace Hub ---
async function loadWorkspaces() {
    workspaceList.innerHTML = '';
    const workspaces = await api.getAllWorkspaces();
    
    workspaces.forEach(ws => {
        const div = document.createElement('div');
        div.style.cssText = "display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.05); padding:12px; border-radius:8px;";
        
        const name = document.createElement('strong');
        name.innerText = ws.name;
        
        const joinBtn = document.createElement('button');
        joinBtn.className = "primary-btn";
        joinBtn.style.cssText = "width:auto; padding:6px 12px; font-size:12px;";
        joinBtn.innerText = "Join";
        joinBtn.onclick = async () => {
            await api.joinWorkspace(ws.id);
            enterWorkspace(ws);
        };
        
        div.appendChild(name);
        div.appendChild(joinBtn);
        workspaceList.appendChild(div);
    });
}

createWorkspaceBtn.addEventListener('click', async () => {
    const name = newWorkspaceName.value;
    if (!name) return;
    const ws = await api.createWorkspace(name);
    enterWorkspace(ws);
});

async function enterWorkspace(ws) {
    activeWorkspaceId = ws.id;
    workspaceScreen.style.display = 'none';
    appScreen.classList.add('active');
    
    document.getElementById('current-workspace-name').innerText = ws.name;
    
    // Setup WebSockets
    wsManager.onMessage((msg) => {
        // Deduplicate our own optimistic messages
        if (msg.content === lastSentMessageContent && (Date.now() - lastSentMessageTime) < 2000) {
            return;
        }
        drawMessage(msg.author_username || msg.user_id, msg.content, new Date(msg.created_at).toLocaleTimeString());
    });

    await loadSidebarChannels();
    await loadSidebarDMs();
    
    // Set up background sync for Channel/DM invites!
    setInterval(() => {
        if (activeWorkspaceId) {
            loadSidebarChannels();
            loadSidebarDMs();
        }
    }, 10000);
}

// --- 3. Channel Browser & Creation ---
async function loadSidebarChannels() {
    const channels = await api.getMyChannels(activeWorkspaceId);
    
    // Keep a set of existing channels to avoid redrawing if not needed
    const existing = new Set(Array.from(channelList.children).map(c => c.id.replace('ch-link-', '')));
    
    channels.forEach(ch => {
        if (!existing.has(ch.id)) {
            addChannelToSidebar(ch.id, ch.name, ch.is_public);
        }
    });
    
    if (channels.length > 0 && !activeChannelId) {
        switchConversation(channels[0].id, channels[0].name, false, channels[0].is_public);
    }
}

document.getElementById('create-channel-btn').addEventListener('click', () => channelBrowserModal.showModal());

const browserChannelList = document.getElementById('browser-channel-list');
document.getElementById('create-channel-btn').addEventListener('click', async () => {
    browserChannelList.innerHTML = 'Loading...';
    const channels = await api.getChannels(activeWorkspaceId);
    browserChannelList.innerHTML = '';
    
    channels.forEach(ch => {
        const div = document.createElement('div');
        div.style.cssText = "display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.05); padding:10px; border-radius:6px;";
        
        const name = document.createElement('span');
        name.innerText = `# ${ch.name}`;
        
        const joinBtn = document.createElement('button');
        joinBtn.className = "primary-btn";
        joinBtn.style.cssText = "width:auto; padding:4px 10px; font-size:12px;";
        joinBtn.innerText = "Join";
        joinBtn.onclick = async () => {
            await api.joinChannel(ch.id);
            addChannelToSidebar(ch.id, ch.name, ch.is_public);
            channelBrowserModal.close();
        };
        
        div.appendChild(name);
        div.appendChild(joinBtn);
        browserChannelList.appendChild(div);
    });
});

document.getElementById('close-browser-btn').addEventListener('click', () => channelBrowserModal.close());
document.getElementById('show-create-channel-btn').addEventListener('click', () => {
    channelBrowserModal.close();
    channelModal.showModal();
});
document.getElementById('cancel-channel-btn').addEventListener('click', () => channelModal.close());

document.getElementById('submit-channel-btn').addEventListener('click', async () => {
    const name = document.getElementById('new-channel-name').value;
    const privacy = document.getElementById('new-channel-privacy').value;
    if (!name) return;
    
    const isPublic = (privacy === 'public');
    const channel = await api.createChannel(activeWorkspaceId, name, isPublic);
    addChannelToSidebar(channel.id, channel.name, channel.is_public);
    channelModal.close();
});

function addChannelToSidebar(id, name, isPublic) {
    if (document.getElementById(`ch-link-${id}`)) return;
    
    const div = document.createElement('div');
    div.id = `ch-link-${id}`;
    div.className = 'channel-item';
    div.innerText = isPublic ? `# ${name}` : `🔒 ${name}`;
    div.onclick = () => switchConversation(id, name, false, isPublic);
    channelList.appendChild(div);
}

// --- 4. Switching Conversations ---
async function switchConversation(id, name, isDM, isPublic = true) {
    // Reset active states
    document.querySelectorAll('.channel-item').forEach(el => el.classList.remove('active'));
    
    if (id === 'ai-chat') {
        document.getElementById('sidebar-ai-btn').classList.add('active');
        activeChannelId = 'ai-chat';
        isDirectMessage = true;
        currentChatName.innerText = `✨ Workspace AI`;
        messageList.innerHTML = ''; 
        messageInput.disabled = false;
        sendBtn.disabled = false;
        membersBtn.style.display = 'none';
        document.getElementById('invite-channel-btn').style.display = 'none';
        
        // Render history
        aiHistory.forEach(msg => drawMessage(msg.author, msg.text, msg.time));
        return;
    }

    const link = document.getElementById(`ch-link-${id}`);
    if (link) link.classList.add('active');

    activeChannelId = id;
    isDirectMessage = isDM;
    
    if (isDM) {
        currentChatName.innerText = `@ ${name}`;
    } else {
        currentChatName.innerText = isPublic ? `# ${name}` : `🔒 ${name}`;
    }
    
    messageList.innerHTML = ''; 
    messageInput.disabled = false;
    sendBtn.disabled = false;
    
    // Connect WebSocket
    wsManager.connect(id, api.token);

    // Fetch History
    let messages = [];
    if (isDM) {
        messages = await api.getDMMessages(id);
        membersBtn.style.display = 'none'; 
        document.getElementById('invite-channel-btn').style.display = 'none';
    } else {
        messages = await api.getChannelMessages(id);
        membersBtn.style.display = 'block'; 
        document.getElementById('invite-channel-btn').style.display = isPublic ? 'none' : 'block';
        loadMembers(id);
    }
    
    messages.reverse().forEach(msg => {
        drawMessage(msg.author_username || msg.user_id, msg.content, new Date(msg.created_at).toLocaleTimeString());
    });
}

// AI Sidebar Button
document.getElementById('sidebar-ai-btn').addEventListener('click', () => {
    switchConversation('ai-chat', 'Workspace AI', true);
});


// --- 5. Sending Messages ---
sendBtn.addEventListener('click', async () => {
    const content = messageInput.value;
    if (!content || !activeChannelId) return;
    
    messageInput.value = "";
    
    // OPTIMISTIC UI: Draw immediately so it feels blazing fast
    lastSentMessageContent = content;
    lastSentMessageTime = Date.now();
    drawMessage(currentUser || "You", content, "Just now");

    // Route to AI or standard backend
    if (activeChannelId === 'ai-chat') {
        aiHistory.push({ author: currentUser || "You", text: content, time: "Just now" });
        drawMessage("Workspace AI", "Thinking...", "Just now");
        
        // Prepare simple history array for the backend payload
        const historyForBackend = aiHistory
            .filter(m => m.text !== "Thinking..." && m.text !== "Hello! I am your dedicated AI assistant. I have access to all your workspace knowledge. How can I help you?")
            .map(m => ({
                role: m.author === "Workspace AI" ? "assistant" : "user",
                content: m.text
            }));
            
        const response = await api.askAI(activeWorkspaceId, content, historyForBackend.slice(-10)); // send last 10 messages
        messageList.lastChild.remove(); 
        
        aiHistory.push({ author: "Workspace AI", text: response.answer, time: "Just now" });
        drawMessage("Workspace AI", response.answer, "Just now");
        return;
    }
    
    if (isDirectMessage) {
        await api.sendDMMessage(activeChannelId, content);
    } else {
        await api.sendMessage(activeChannelId, content);
    }
});

messageInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendBtn.click();
});

// --- 6. Members Panel ---
membersBtn.addEventListener('click', () => {
    const panel = document.getElementById('members-panel');
    panel.classList.toggle('active');
});

async function loadMembers(channelId) {
    membersList.innerHTML = '';
    const members = await api.getChannelMembers(channelId);
    
    members.forEach(member => {
        const div = document.createElement('div');
        div.className = 'member-item';
        
        const dot = document.createElement('div');
        dot.className = `status-dot ${member.is_online ? 'online' : ''}`;
        
        const name = document.createElement('span');
        name.innerText = member.username || member.user_id.substring(0,8); 
        
        div.appendChild(dot);
        div.appendChild(name);
        membersList.appendChild(div);
    });
}

// --- 7. Direct Messages (DMs) ---
document.getElementById('create-dm-btn').addEventListener('click', async () => {
    const select = document.getElementById('dm-user-select');
    select.innerHTML = '';
    
    const members = await api.getWorkspaceMembers(activeWorkspaceId);
    members.forEach(m => {
        // Don't list ourselves
        if (m.username === currentUser) return;
        
        const option = document.createElement('option');
        option.value = m.user_id;
        option.innerText = m.username || m.user_id;
        select.appendChild(option);
    });
    
    dmModal.showModal();
});

document.getElementById('cancel-dm-btn').addEventListener('click', () => dmModal.close());

document.getElementById('submit-dm-btn').addEventListener('click', async () => {
    const targetUserId = document.getElementById('dm-user-select').value;
    if (!targetUserId) return;
    
    const dm = await api.createDM(activeWorkspaceId, [targetUserId]);
    const targetOption = document.getElementById('dm-user-select').options[document.getElementById('dm-user-select').selectedIndex];
    const targetName = targetOption ? targetOption.innerText : targetUserId.substring(0,8);
    
    if (!document.getElementById(`ch-link-${dm.id}`)) {
        const div = document.createElement('div');
        div.id = `ch-link-${dm.id}`;
        div.className = 'channel-item';
        div.innerText = `@ ${targetName}`;
        div.onclick = () => switchConversation(dm.id, targetName, true);
        dmList.appendChild(div);
    }
    
    switchConversation(dm.id, targetName, true);
    dmModal.close();
});

async function loadSidebarDMs() {
    const dms = await api.getMyDMs(activeWorkspaceId);
    const existing = new Set(Array.from(dmList.children).map(c => c.id.replace('ch-link-', '')));
    
    dms.forEach(dm => {
        if (!existing.has(dm.id)) {
            const div = document.createElement('div');
            div.id = `ch-link-${dm.id}`;
            div.className = 'channel-item';
            div.innerText = `@ ${dm.other_member_name}`;
            div.onclick = () => switchConversation(dm.id, dm.other_member_name, true);
            dmList.appendChild(div);
        }
    });
}

// --- 8. Invites ---
const inviteChannelModal = document.getElementById('invite-channel-modal');

document.getElementById('invite-channel-btn').addEventListener('click', async () => {
    const select = document.getElementById('invite-user-select');
    select.innerHTML = '';
    
    const members = await api.getWorkspaceMembers(activeWorkspaceId);
    members.forEach(m => {
        if (m.username === currentUser) return;
        
        const option = document.createElement('option');
        option.value = m.user_id;
        option.innerText = m.username || m.user_id;
        select.appendChild(option);
    });
    
    inviteChannelModal.showModal();
});

document.getElementById('cancel-invite-btn').addEventListener('click', () => inviteChannelModal.close());

document.getElementById('submit-invite-btn').addEventListener('click', async () => {
    const targetUserId = document.getElementById('invite-user-select').value;
    if (!targetUserId) return;
    
    try {
        await api.inviteToChannel(activeChannelId, targetUserId);
        loadMembers(activeChannelId);
        inviteChannelModal.close();
    } catch (e) {
        alert(e.message);
    }
});

// --- Helper Functions ---
function drawMessage(author, text, time) {
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message';
    msgDiv.innerHTML = `
        <div class="avatar">${author.substring(0,2).toUpperCase()}</div>
        <div class="msg-content">
            <h4>${author} <span class="msg-time">${time}</span></h4>
            <div class="msg-text">${text}</div>
        </div>
    `;
    messageList.appendChild(msgDiv);
    messageList.scrollTop = messageList.scrollHeight;
}
