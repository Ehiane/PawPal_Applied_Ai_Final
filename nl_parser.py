"""
Natural Language Task Parser using Claude Haiku.

Converts user input like "Walk Fluffy tomorrow at 9am for 30 minutes"
into structured Task objects with automatic field extraction.
"""

import os
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()


class NLTaskParser:
    """Parse natural language task descriptions using Claude."""

    def __init__(self, client=None):
        """Initialize parser with optional Anthropic client."""
        self.client = client
        if client is None and os.environ.get("ANTHROPIC_API_KEY"):
            try:
                import anthropic
                self.client = anthropic.Anthropic()
            except ImportError:
                self.client = None

    def parse(self, user_input: str, available_pets: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parse natural language task input into structured data.

        Args:
            user_input: e.g., "Walk Fluffy tomorrow at 9am for 30 minutes"
            available_pets: Dict mapping pet names to Pet objects

        Returns:
            Dict with keys: description, pet_name, date, time, duration, priority, frequency
            Returns None if parsing fails
        """
        if not self.client:
            return self._parse_with_fallback(user_input, available_pets)

        pet_names = list(available_pets.keys())

        system_prompt = f"""You are a pet scheduling assistant. Parse natural language task descriptions.

Available pets: {', '.join(pet_names)}

Extract:
- description: what to do (e.g., "walk", "feed", "groom")
- pet_name: which pet (must match available list exactly)
- date: YYYY-MM-DD (today is {datetime.now().strftime('%Y-%m-%d')})
- time: HH:MM in 24-hour format
- duration: minutes (default 30)
- priority: HIGH/MEDIUM/LOW (default MEDIUM)
- frequency: ONCE/DAILY/WEEKLY/MONTHLY (default ONCE)

Return ONLY valid JSON, no markdown or extra text."""

        user_prompt = f"Parse this: {user_input}"

        try:
            response = self.client.messages.create(
                model="claude-haiku-4-5",
                max_tokens=256,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )

            text = next((b.text for b in response.content if b.type == "text"), None)
            if not text:
                return None

            data = json.loads(text)

            # Validate pet name
            if data.get("pet_name") not in available_pets:
                return None

            # Validate and convert date
            try:
                date_obj = datetime.strptime(data.get("date", datetime.now().strftime("%Y-%m-%d")), "%Y-%m-%d")
            except ValueError:
                return None

            # Validate and convert time
            try:
                time_obj = datetime.strptime(data.get("time", "09:00"), "%H:%M").time()
            except ValueError:
                return None

            return {
                "description": data.get("description", "Task").strip(),
                "pet_name": data.get("pet_name"),
                "date": date_obj.date(),
                "time": time_obj,
                "duration": max(1, min(240, int(data.get("duration", 30)))),
                "priority": data.get("priority", "MEDIUM"),
                "frequency": data.get("frequency", "ONCE"),
            }

        except Exception:
            return None

    def _parse_with_fallback(self, user_input: str, available_pets: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Simple regex-based fallback when API unavailable.
        Handles: "task_desc for pet_name [time] [duration]"
        """
        import re

        text = user_input.lower()
        pet_names = {name.lower(): name for name in available_pets.keys()}

        # Find pet name
        found_pet = None
        for lower_name, actual_name in pet_names.items():
            if lower_name in text:
                found_pet = actual_name
                break

        if not found_pet:
            return None

        # Extract time (HH:MM or H:MM or Hh or ham/pm)
        time_match = re.search(r"(\d{1,2}):?(\d{2})?\s*(am|pm)?", text)
        time_obj = datetime.now().time()
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            if time_match.group(3):
                if time_match.group(3) == "pm" and hour != 12:
                    hour += 12
                elif time_match.group(3) == "am" and hour == 12:
                    hour = 0
            time_obj = datetime.strptime(f"{hour:02d}:{minute:02d}", "%H:%M").time()

        # Extract duration (number + min/minute/minutes)
        duration_match = re.search(r"(\d+)\s*(min|minute|minutes)", text)
        duration = int(duration_match.group(1)) if duration_match else 30

        # Extract date keywords
        date_obj = datetime.now().date()
        if "tomorrow" in text:
            date_obj = (datetime.now() + timedelta(days=1)).date()
        elif "next week" in text:
            date_obj = (datetime.now() + timedelta(days=7)).date()

        # Get description (words before pet name, or "Task")
        description = "Task"
        pet_index = text.find(found_pet.lower())
        if pet_index > 10:
            description = text[:pet_index].strip().title()[:50]

        return {
            "description": description or "Task",
            "pet_name": found_pet,
            "date": date_obj,
            "time": time_obj,
            "duration": max(1, min(240, duration)),
            "priority": "MEDIUM",
            "frequency": "ONCE",
        }
