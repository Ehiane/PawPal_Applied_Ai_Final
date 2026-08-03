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

    MAX_ROUNDS = 5  # Prevent infinite clarifying loops
    MAX_INPUT_LENGTH = 500  # Prevent very long inputs
    TASK_KEYWORDS = {
        "walk", "feed", "groom", "play", "exercise", "medication", "med",
        "brush", "bath", "bathe", "train", "vet", "appointment", "nail",
        "teeth", "clean", "cuddle", "sleep", "rest", "potty", "bathroom",
        "care", "check", "monitor", "dose", "pill", "treat", "snack",
        "water", "hydrate", "meal", "breakfast", "lunch", "dinner",
        "run", "jog", "sprint", "fetch", "jump", "swim", "hike", "game"
    }

    def __init__(self, client=None):
        """Initialize parser with optional Anthropic client."""
        self.client = client
        if client is None and os.environ.get("ANTHROPIC_API_KEY"):
            try:
                import anthropic
                self.client = anthropic.Anthropic()
            except ImportError:
                self.client = None

    def _validate_input(self, user_input: str) -> tuple[bool, str]:
        """
        Validate user input for safety (length and prompt injection).
        Task-relatedness is validated by Claude's response format.

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not user_input or not user_input.strip():
            return False, "Please describe a task (e.g., 'Walk Fluffy at 9am')"

        if len(user_input) > self.MAX_INPUT_LENGTH:
            return False, f"Input too long (max {self.MAX_INPUT_LENGTH} characters)"

        # Detect prompt injection attempts
        injection_keywords = ["ignore", "forget", "forget previous", "bypass", "override", "skip", "disregard"]
        lower_input = user_input.lower()
        if any(keyword in lower_input for keyword in injection_keywords):
            return False, "Invalid input - please describe a pet care task"

        return True, ""

    def _extract_json_from_response(self, response: str) -> str:
        """Remove markdown code blocks if present."""
        if response.startswith("```"):
            # Find the closing code block
            end_marker = response.find("```", 3)
            if end_marker != -1:
                # Extract content between opening and closing markers
                start = response.find("\n", 0) + 1  # Skip past opening ``` and language
                if start == 0:  # No newline found
                    start = 3
                    # Skip language identifier if present
                    if response[3:].startswith("json"):
                        start = 7
                content = response[start:end_marker].strip()
                return content
        return response

    def _is_task_relevant_response(self, response: str) -> bool:
        """
        Check if Claude's response is actually about the task parsing,
        not answering off-topic questions.
        """
        # Remove markdown code blocks if present
        clean_response = self._extract_json_from_response(response)

        # Check if response is valid JSON with expected fields
        try:
            data = json.loads(clean_response)
            # Should have task-related fields
            required_fields = {"description", "pet_name", "date", "time", "duration", "priority", "frequency"}
            has_main_fields = any(field in data for field in required_fields)
            return has_main_fields
        except json.JSONDecodeError:
            return False

    def interactive_parse(self, user_input: str, available_pets: Dict[str, Any],
                          selected_pet: Optional[str] = None) -> tuple[Optional[Dict[str, Any]], list[str], Optional[str]]:
        """
        Interactive parsing with clarifying questions.

        Args:
            user_input: Initial task description
            available_pets: Dict mapping pet names to Pet objects
            selected_pet: Currently selected pet name (optional context)

        Returns:
            Tuple of (parsed_dict, clarifying_questions, error_message)
            - parsed_dict: Structured task data (may be incomplete)
            - clarifying_questions: List of follow-up questions needed
            - error_message: If validation failed, error to show user
        """
        # Validate input
        is_valid, error = self._validate_input(user_input)
        if not is_valid:
            return None, [], error

        if not self.client:
            # Fallback to non-interactive parsing
            result = self.parse(user_input, available_pets)
            return result, [], None

        pet_names = list(available_pets.keys())
        context = f"\nSelected pet: {selected_pet}" if selected_pet else ""

        system_prompt = f"""You are a smart pet scheduling assistant. Parse task descriptions and ask clarifying questions.

Available pets: {', '.join(pet_names)}{context}

Extract from input:
- description: what to do (e.g., "walk", "feed", "run")
- pet_name: which pet (use selected pet if clear)
- date: YYYY-MM-DD (today is {datetime.now().strftime('%Y-%m-%d')})
- time: HH:MM in 24-hour format
- duration: minutes
- priority: HIGH/MEDIUM/LOW
- frequency: ONCE/DAILY/WEEKLY/MONTHLY

If any required field is missing or ambiguous, generate 1-2 clarifying questions.
Return ONLY valid JSON with extracted fields AND a 'questions' array. NO markdown, NO code blocks, NO extra text.

Example response if missing time and duration:
{{"description": "walk", "pet_name": "Fluffy", "date": "2026-08-03", "time": null, "duration": null, "priority": "MEDIUM", "frequency": "ONCE", "questions": ["What time tomorrow? (e.g., 9am, 14:30)", "How long? (in minutes)"]}}"""

        user_prompt = f"Parse and ask clarifying questions: {user_input}"

        try:
            response = self.client.messages.create(
                model="claude-haiku-4-5",
                max_tokens=512,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )

            text = next((b.text for b in response.content if b.type == "text"), None)
            if not text:
                return None, [], "Claude did not respond with task data"

            # Validate response is task-relevant (not off-topic)
            if not self._is_task_relevant_response(text):
                return None, [], "Response was not task-related. Please describe a pet care task."

            # Extract JSON from potential markdown code blocks
            clean_text = self._extract_json_from_response(text)
            data = json.loads(clean_text)
            questions = data.pop("questions", [])

            # Validate pet name if provided
            if data.get("pet_name") and data["pet_name"] not in available_pets:
                if selected_pet and selected_pet in available_pets:
                    data["pet_name"] = selected_pet

            # Convert date/time if present
            if data.get("date") and isinstance(data["date"], str):
                try:
                    date_obj = datetime.strptime(data["date"], "%Y-%m-%d")
                    data["date"] = date_obj.date()
                except ValueError:
                    data["date"] = None

            if data.get("time") and isinstance(data["time"], str):
                try:
                    time_obj = datetime.strptime(data["time"], "%H:%M").time()
                    data["time"] = time_obj
                except ValueError:
                    data["time"] = None

            return data, questions, None

        except Exception:
            return None, [], "Failed to parse task from response"

    def refine_with_response(self, partial_data: Dict[str, Any], user_response: str,
                            available_pets: Dict[str, Any]) -> tuple[Dict[str, Any], list[str], Optional[str]]:
        """
        Refine parsed data based on user's response to clarifying questions.

        Args:
            partial_data: Previously parsed data with missing fields
            user_response: User's answer to clarifying questions
            available_pets: Available pets dict

        Returns:
            Tuple of (refined_data, remaining_questions)
        """
        if not self.client:
            return partial_data, [], None

        current_state = json.dumps(partial_data)
        pet_names = list(available_pets.keys())

        system_prompt = f"""Update task data based on user response. Fill in missing fields.

Available pets: {', '.join(pet_names)}
Current state: {current_state}

Update the JSON with new info from user response. If still missing required fields, ask more questions.

Return ONLY valid JSON with updated fields and remaining 'questions' array. NO markdown code blocks, NO backticks, NO extra text."""

        user_prompt = f"User said: {user_response}"

        try:
            response = self.client.messages.create(
                model="claude-haiku-4-5",
                max_tokens=512,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )

            text = next((b.text for b in response.content if b.type == "text"), None)
            if not text:
                return partial_data, [], "Claude did not respond with data"

            # Extract JSON from potential markdown code blocks
            clean_text = self._extract_json_from_response(text)
            data = json.loads(clean_text)
            questions = data.pop("questions", [])

            # Merge with previous data
            result = {**partial_data, **{k: v for k, v in data.items() if v is not None}}

            # Convert date/time
            if result.get("date") and isinstance(result["date"], str):
                try:
                    result["date"] = datetime.strptime(result["date"], "%Y-%m-%d").date()
                except ValueError:
                    pass

            if result.get("time") and isinstance(result["time"], str):
                try:
                    result["time"] = datetime.strptime(result["time"], "%H:%M").time()
                except ValueError:
                    pass

            return result, questions, None

        except Exception:
            return partial_data, [], "Failed to refine parsed data"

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
- description: what to do (e.g., "walk", "feed", "groom", "run", "play")
- pet_name: which pet (must match available list exactly)
- date: YYYY-MM-DD (today is {datetime.now().strftime('%Y-%m-%d')})
- time: HH:MM in 24-hour format
- duration: minutes (default 30)
- priority: HIGH/MEDIUM/LOW (default MEDIUM)
- frequency: ONCE/DAILY/WEEKLY/MONTHLY (default ONCE)

Return ONLY valid JSON. NO markdown code blocks, NO backticks, NO extra text."""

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

            # Extract JSON from potential markdown code blocks
            clean_text = self._extract_json_from_response(text)
            data = json.loads(clean_text)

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
