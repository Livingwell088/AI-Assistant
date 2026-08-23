import Api from "./Api"


const chatApi = {
    healthAPI: {
        health: async () => {
            const result = await (Api.get("/health"))

            return result.data
        }

    },
    chatAPI: {
        chat: async (request) => {
            const result = await (Api.post("/chat", request))

            return result.data;
        },

        reset: async (request) => {

            const result = await Api.post("/chat/reset", request)

            return result.data
        }

    }
}

export default chatApi;
