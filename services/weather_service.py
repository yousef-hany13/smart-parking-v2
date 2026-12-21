import random

class WeatherService:
    def __init__(self):
        self.conditions = ["Sunny", "Cloudy", "Rainy", "Foggy", "Clear"]
        self.current = "Sunny"
        self.temp = 25

    def update(self):
        self.current = random.choice(self.conditions)
        self.temp = random.randint(15, 38)
        return self.current, self.temp

    def get_status_emoji(self):
        emojis = {
            "Sunny": "☀️",
            "Cloudy": "☁️",
            "Rainy": "🌧️",
            "Foggy": "🌫️",
            "Clear": "🌙"
        }
        return emojis.get(self.current, "🌡️")
