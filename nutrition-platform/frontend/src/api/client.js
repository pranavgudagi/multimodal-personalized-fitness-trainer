const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch (e) {
    throw new ApiError("Can't reach the nutrition backend — is it running on :8000?", 0);
  }
  if (!res.ok) {
    let detail = "Request failed";
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch (_) {}
    throw new ApiError(detail, res.status);
  }
  return res.json();
}

export const api = {
  health: () => request("/api/health"),

  createProfile: (profile) =>
    request("/api/users/profile", { method: "POST", body: JSON.stringify(profile) }),
  getProfile: (id) => request(`/api/users/profile/${id}`),

  createWorkout: (workout) =>
    request("/api/workouts", { method: "POST", body: JSON.stringify(workout) }),
  generateMockWorkout: (weightKg, exercise) =>
    request(`/api/workouts/mock?weight_kg=${weightKg}${exercise ? `&exercise=${encodeURIComponent(exercise)}` : ""}`, {
      method: "POST",
    }),
  getWorkout: (id) => request(`/api/workouts/${id}`),
  listWorkouts: (userId) => request(`/api/workouts${userId ? `?user_id=${userId}` : ""}`),

  recommend: (sessionId, userId, forceProvider) =>
    request("/api/nutrition/recommend", {
      method: "POST",
      body: JSON.stringify({ sessionId, userId, forceProvider }),
    }),
  getRecommendation: (sessionId) => request(`/api/nutrition/${sessionId}`),
};

export { ApiError };
