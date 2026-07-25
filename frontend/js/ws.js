class WebSocketManager {
    constructor() {
        this.socket = null;
        this.currentChannelId = null;
        this.onMessageCallback = null;
    }

    connect(channelId, token) {
        // Disconnect old socket if it exists
        if (this.socket) {
            this.socket.close();
        }

        this.currentChannelId = channelId;
        const wsUrl = `ws://${window.location.host}/ws/${channelId}?token=${token}`;
        
        console.log(`Connecting to WS: ${wsUrl}`);
        this.socket = new WebSocket(wsUrl);

        this.socket.onopen = () => {
            console.log(`Connected to channel ${channelId}`);
        };

        this.socket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (this.onMessageCallback) {
                this.onMessageCallback(data);
            }
        };

        this.socket.onclose = () => {
            console.log("WebSocket disconnected");
        };

        this.socket.onerror = (error) => {
            console.error("WebSocket Error:", error);
        };
    }

    onMessage(callback) {
        this.onMessageCallback = callback;
    }
}

const wsManager = new WebSocketManager();
