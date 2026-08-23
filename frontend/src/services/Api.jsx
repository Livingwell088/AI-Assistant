import axios from "axios";


const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;
const API_TIMEOUT_MS = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 70000);

if (!API_BASE_URL) {
    throw new Error("VITE_API_BASE_URL is required");
}

if (!Number.isFinite(API_TIMEOUT_MS) || API_TIMEOUT_MS <= 0) {
    throw new Error("VITE_API_TIMEOUT_MS must be a positive number");
}

const Api = axios.create({
    baseURL: API_BASE_URL,
    timeout: API_TIMEOUT_MS,
    headers: {
        Accept: "application/json",
        "Content-Type": "application/json"
    }
})

export default Api;
