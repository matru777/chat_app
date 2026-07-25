class ApiClient {
    constructor() {
        this.token = null;
    }

    setToken(token) {
        this.token = token;
    }

    getHeaders() {
        return {
            'Content-Type': 'application/json',
            ...(this.token ? { 'Authorization': `Bearer ${this.token}` } : {})
        };
    }

    async register(email, password, username) {
        const res = await fetch('/auth/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password, username })
        });
        
        if (!res.ok) {
            const errorData = await res.json();
            // FastAPI returns errors in a "detail" field
            throw new Error(errorData.detail || "Registration failed");
        }
        
        return await res.json();
    }

    async login(username, password) {
        const formData = new FormData();
        formData.append('username', username);
        formData.append('password', password);
        
        const res = await fetch('/auth/login', { method: 'POST', body: formData });
        if (!res.ok) throw new Error("Login failed");
        
        const data = await res.json();
        this.setToken(data.access_token);
        return data;
    }

    // Workspaces
    async getAllWorkspaces() {
        const res = await fetch('/workspaces/', { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    async joinWorkspace(workspaceId) {
        const res = await fetch(`/workspaces/${workspaceId}/join`, {
            method: 'POST',
            headers: this.getHeaders()
        });
        if (!res.ok) throw new Error("Could not join workspace");
        return await res.json();
    }

    async createWorkspace(name) {
        const res = await fetch('/workspaces/', {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ name })
        });
        return await res.json();
    }

    async getWorkspaceMembers(workspaceId) {
        const res = await fetch(`/workspaces/${workspaceId}/members`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    // Channels
    async getChannels(workspaceId) {
        const res = await fetch(`/channels/?workspace_id=${workspaceId}`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    async getMyChannels(workspaceId) {
        const res = await fetch(`/channels/me?workspace_id=${workspaceId}`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    async joinChannel(channelId) {
        const res = await fetch(`/channels/${channelId}/join`, {
            method: 'POST',
            headers: this.getHeaders()
        });
        if (!res.ok) throw new Error("Could not join channel");
        return await res.json();
    }

    async createChannel(workspaceId, name, isPublic = true) {
        const res = await fetch('/channels/', {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ name, workspace_id: workspaceId, is_public: isPublic })
        });
        return await res.json();
    }

    async getChannelMessages(channelId) {
        const res = await fetch(`/channels/${channelId}/messages?limit=50`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }
    
    async getChannelMembers(channelId) {
        const res = await fetch(`/channels/${channelId}/members`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    async inviteToChannel(channelId, userId) {
        const res = await fetch(`/channels/${channelId}/invite`, {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ user_id: userId })
        });
        if (!res.ok) {
            const data = await res.json();
            throw new Error(data.detail || "Could not invite");
        }
        return await res.json();
    }

    async sendMessage(channelId, content) {
        const res = await fetch(`/channels/${channelId}/messages`, {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ content, mentioned_user_ids: [] })
        });
        return await res.json();
    }

    // Direct Messages
    async createDM(workspaceId, memberIds) {
        const res = await fetch(`/workspaces/${workspaceId}/direct_conversations`, {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ member_ids: memberIds })
        });
        return await res.json();
    }

    async getMyDMs(workspaceId) {
        const res = await fetch(`/workspaces/${workspaceId}/direct_conversations`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    async sendDMMessage(conversationId, content) {
        const res = await fetch(`/direct_conversations/${conversationId}/messages`, {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ content, mentioned_user_ids: [] })
        });
        return await res.json();
    }

    async getDMMessages(conversationId) {
        const res = await fetch(`/direct_conversations/${conversationId}/messages?limit=50`, { headers: this.getHeaders() });
        if (!res.ok) return [];
        return await res.json();
    }

    // AI
    async askAI(workspaceId, message, history = []) {
        const res = await fetch('/ai/chat', {
            method: 'POST',
            headers: this.getHeaders(),
            body: JSON.stringify({ message, workspace_id: workspaceId, history })
        });
        return await res.json();
    }
}

const api = new ApiClient();
