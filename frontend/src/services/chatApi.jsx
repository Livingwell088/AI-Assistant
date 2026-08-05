import axios from "axios";
import Api from "./Api"


const chatApi = {
    healthAPI: {
        health: async () => {

            console.log("API URL:", API_BASE_URL)

            const result = await (Api.get("/health"))

            return result.data
        }

    },
    chatAPI: {
        chat: async (request) => {
            // console.log(request)

            const result = await (Api.post("/chat", request))
            // console.log(result.data)

            return result.data;
        },

        reset: async (request) => {

            const result = await Api.post("/chat/reset", request)

            return result.data
        }

    }
}

export default chatApi;