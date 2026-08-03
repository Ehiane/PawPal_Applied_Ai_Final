import streamlit as st
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pawpal_system import Owner, Pet, Schedule, Task, PriorityLevel, Frequency, Scheduler
from agent import ConflictResolutionAgent
from nl_parser import NLTaskParser

# Load environment variables for API key
load_dotenv()

"""
PawPal+ Backend Integration Flow
=================================

Form Submission -> Backend Method Call -> Session State Update -> UI Rerun

ADD PET FLOW:
1. User fills: pet name, breed, age
2. Click "Add Pet" -> Pet constructor creates instance with owner reference
3. Owner.add_pet(pet) -> adds pet to owner's pets list (single source of truth)
4. Owner.add_schedule(schedule) -> validates pet belongs to owner, adds schedule
5. UI rerun -> pets list refreshes via st.session_state.owner.get_pets()

ADD TASK FLOW:
1. User selects pet from sidebar, fills: description, time, duration, priority, frequency
2. Click "Add Task" -> Task constructor creates instance with pet reference
3. Schedule.add_task(task) -> validates task.pet == schedule.pet (prevents cross-pet contamination)
4. Owner's schedules list updated -> accessible via st.session_state.owner.schedules
5. UI rerun -> Scheduler.get_all_tasks_for_owner() retrieves all tasks through Owner's schedules

KEY DESIGN PATTERNS:
- Owner is the gatekeeper: pets and schedules must go through Owner methods
- Schedule validates pet ownership at task addition time
- Task always has pet and schedule references (bidirectional integrity)
- UI queries through Scheduler layer for read operations (retrieval, sorting, filtering)
"""

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="wide")

st.title("🐾 PawPal+")

st.markdown(
    """
Welcome to PawPal+, your pet care scheduling assistant.

Plan and manage care tasks for your pets with intelligent scheduling and priority management.
"""
)

# Initialize session state for owner, scheduler, and UI state
if "owner" not in st.session_state:
    st.session_state.owner = None
if "scheduler" not in st.session_state:
    st.session_state.scheduler = Scheduler()
if "current_pet" not in st.session_state:
    st.session_state.current_pet = None

# Sidebar: Owner and Pet Management
with st.sidebar:
    st.header("Owner & Pet Setup")

    owner_name = st.text_input("Owner name", value="Jordan", key="owner_name_input")

    if st.button("Create/Load Owner"):
        # Check if owner already exists in session state
        if st.session_state.owner is None:
            st.session_state.owner = Owner(name=owner_name)
            st.session_state.scheduler.add_owner(st.session_state.owner)
            st.success(f"Owner '{owner_name}' created!")
        else:
            st.info(f"Owner '{st.session_state.owner.get_name()}' already exists. Add pets or tasks.")

    if st.session_state.owner:
        st.divider()
        st.subheader("Pets")

        # Add new pet form
        with st.expander("Add a new pet"):
            pet_name = st.text_input("Pet name", value="Mochi", key="pet_name_input")
            pet_breed = st.text_input("Breed", value="Labrador", key="pet_breed_input")
            pet_age = st.number_input("Age (years)", min_value=0, max_value=30, value=2, key="pet_age_input")

            if st.button("Add Pet"):
                try:
                    # Owner.add_pet() is the single source of truth for pet creation
                    new_pet = Pet(name=pet_name, breed=pet_breed, age=pet_age, owner=st.session_state.owner)
                    st.session_state.owner.add_pet(new_pet)

                    # Owner.add_schedule() validates that the pet belongs to this owner
                    new_schedule = Schedule(pet=new_pet)
                    st.session_state.owner.add_schedule(new_schedule)

                    st.success(f"Pet '{pet_name}' added!")
                    st.rerun()
                except ValueError as ve:
                    st.error(f"Validation error: {ve}")
                except Exception as e:
                    st.error(f"Error adding pet: {e}")

        # Display existing pets
        pets = st.session_state.owner.get_pets()
        if pets:
            st.write("**Your Pets:**")
            for pet in pets:
                col1, col2, col3 = st.columns([2, 1, 1])
                with col1:
                    if st.button(f"📋 {pet.get_name()} ({pet.get_breed()})", key=f"pet_{pet.pet_id}"):
                        st.session_state.current_pet = pet
                with col2:
                    st.caption(f"{pet.get_age()} yo")
                with col3:
                    st.caption(f"{len(pet.get_tasks())} tasks")
        else:
            st.info("No pets yet. Add one above.")

# Main content area
if st.session_state.owner:
    col1, col2 = st.columns([2, 1])

    with col1:
        st.header(f"Schedule for {st.session_state.owner.get_name()}")
    with col2:
        if st.button("Refresh Schedule"):
            st.rerun()

    st.divider()

    # Task management section
    st.subheader("Add a Task")

    if st.session_state.current_pet:
        # Toggle between form and natural language input
        input_mode = st.radio("Input method:", ["Form", "Natural Language"], horizontal=True, key="input_mode")

        if input_mode == "Natural Language":
            st.info("💬 Describe your task naturally. I'll ask clarifying questions if needed:\n\"Walk the dog tomorrow\", \"Feed Fluffy by 5pm\", \"Play with Whiskers\"")

            nl_input = st.text_input("Describe the task:", placeholder="Walk the pet tomorrow at 9am for 20 min", key="nl_input")

            if nl_input and nl_input != st.session_state.get("last_nl_input", ""):
                st.session_state.last_nl_input = nl_input
                st.session_state.nl_conversation = []
                st.session_state.nl_parsed_data = None
                st.session_state.task_just_created = False

            parser = NLTaskParser()
            pet_names = {pet.get_name(): pet for pet in st.session_state.owner.get_pets()}
            selected_pet = st.session_state.current_pet.get_name() if st.session_state.current_pet else None

            # Initialize conversation if not exists
            if nl_input and "nl_conversation" not in st.session_state:
                st.session_state.nl_conversation = []
                st.session_state.nl_parsed_data = None

            # First parse attempt
            if nl_input and len(st.session_state.get("nl_conversation", [])) == 0:
                parsed, questions, error = parser.interactive_parse(nl_input, pet_names, selected_pet)

                if error:
                    st.error(f"❌ {error}")
                    st.session_state.nl_conversation = []
                    st.session_state.nl_parsed_data = None
                else:
                    st.session_state.nl_parsed_data = parsed
                    if questions:
                        st.session_state.nl_conversation.append({"role": "assistant", "questions": questions})

            # Display clarifying form if we have parsed data and questions
            # (but not if we just created a task and the page is refreshing)
            if (st.session_state.get("nl_conversation") and st.session_state.get("nl_parsed_data")
                and not st.session_state.get("task_just_created", False)):
                parsed = st.session_state.nl_parsed_data
                last_msg = st.session_state.nl_conversation[-1] if st.session_state.nl_conversation else {}

                if last_msg.get("questions"):
                    st.markdown("### Complete the Task Details")
                    st.markdown("Fill in any missing information:")

                    # Create a form for missing fields
                    with st.form("nl_clarification_form"):
                        form_cols = st.columns(2)

                        # Duration field
                        if not parsed.get("duration") or parsed.get("duration") is None:
                            with form_cols[0]:
                                duration = st.number_input(
                                    "Duration (minutes)",
                                    min_value=1,
                                    max_value=240,
                                    value=30,
                                    key="nl_duration_input"
                                )
                                parsed["duration"] = duration

                        # Priority field
                        if not parsed.get("priority") or parsed.get("priority") is None:
                            with form_cols[1]:
                                priority = st.selectbox(
                                    "Priority",
                                    ["HIGH", "MEDIUM", "LOW"],
                                    index=1,
                                    key="nl_priority_input"
                                )
                                parsed["priority"] = priority

                        # Frequency field - always editable
                        with form_cols[0]:
                            current_freq_index = 0
                            if parsed.get("frequency"):
                                freq_options = ["ONCE", "DAILY", "WEEKLY", "MONTHLY"]
                                try:
                                    current_freq_index = freq_options.index(parsed["frequency"])
                                except ValueError:
                                    current_freq_index = 0
                            frequency = st.selectbox(
                                "Frequency",
                                ["ONCE", "DAILY", "WEEKLY", "MONTHLY"],
                                index=current_freq_index,
                                key="nl_frequency_input"
                            )
                            parsed["frequency"] = frequency

                        # Time field
                        if not parsed.get("time") or parsed.get("time") is None:
                            with form_cols[1]:
                                time_str = st.text_input(
                                    "Time (HH:MM)",
                                    value="09:00",
                                    key="nl_time_input"
                                )
                                try:
                                    parsed["time"] = datetime.strptime(time_str, "%H:%M").time()
                                except ValueError:
                                    st.error("Invalid time format. Use HH:MM")

                        # Submit button
                        submitted = st.form_submit_button("✓ Confirm Task Details", use_container_width=True)

                        if submitted:
                            st.session_state.nl_parsed_data = parsed
                            st.session_state.nl_conversation.append({"role": "user", "content": "Confirmed"})
                            st.rerun()

            # Show parsed result
            parsed = st.session_state.get("nl_parsed_data")
            if parsed and all(parsed.get(k) for k in ["description", "pet_name", "date", "time", "duration"]):
                st.success("✓ All details captured!")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.write(f"**Pet:** {parsed['pet_name']}")
                    st.write(f"**Date:** {parsed['date']}")
                with col2:
                    st.write(f"**Time:** {parsed['time'].strftime('%H:%M')}")
                    st.write(f"**Duration:** {parsed['duration']} min")
                with col3:
                    st.write(f"**Priority:** {parsed['priority']}")
                    st.write(f"**Frequency:** {parsed['frequency']}")

                if st.button("✓ Create Task", key="nl_create", use_container_width=True):
                    try:
                        task_time_dt = datetime.combine(parsed['date'], parsed['time'])
                        new_task = Task(
                            description=parsed['description'],
                            time=task_time_dt,
                            priority=PriorityLevel[parsed['priority']],
                            frequency=Frequency[parsed['frequency']],
                            duration=parsed['duration'],
                            pet=pet_names[parsed['pet_name']],
                            owner_preferences={},
                        )

                        pet_schedule = next(
                            (s for s in st.session_state.owner.schedules if s.get_pet() == pet_names[parsed['pet_name']]),
                            None
                        )

                        if pet_schedule:
                            pet_schedule.add_task(new_task)
                            st.success(f"✓ Task '{parsed['description']}' created for {parsed['pet_name']}!")

                            # Clear NL state to allow same prompt to be reused
                            st.session_state.nl_conversation = []
                            st.session_state.nl_parsed_data = None
                            st.session_state.last_nl_input = ""  # Allow same prompt to be used again

                            # Check for conflicts with new task
                            st.cache_data.clear()
                            all_conflicts = st.session_state.scheduler.find_conflicts_for_owner(st.session_state.owner)
                            owner_conflicts = st.session_state.scheduler.find_owner_level_conflicts_for_owner(st.session_state.owner)

                            if all_conflicts or owner_conflicts:
                                st.warning("⚠️ This new task creates scheduling conflicts!")

                                # Get AI suggestions for conflicts
                                agent = ConflictResolutionAgent(st.session_state.scheduler)

                                # Handle same-pet conflicts
                                if all_conflicts:
                                    st.info("**Same-pet conflicts:**")
                                    same_pet_suggestions = agent.resolve_conflicts_for_owner(st.session_state.owner)
                                    for idx, (task1, task2) in enumerate(all_conflicts):
                                        overlap_start = max(task1.time, task2.time)
                                        overlap_end = min(task1.get_end_time(), task2.get_end_time())
                                        overlap_minutes = int((overlap_end - overlap_start).total_seconds() / 60)

                                        st.write(f"- {task1.pet.get_name()}: **{task1.description}** vs **{task2.description}** (overlap: {overlap_minutes}m)")

                                # Handle owner-level conflicts
                                if owner_conflicts:
                                    st.info("**Owner-level conflicts (you're double-booked):**")
                                    owner_suggestions = agent.resolve_owner_level_conflicts(st.session_state.owner)
                                    for idx, (task1, task2) in enumerate(owner_conflicts):
                                        st.write(f"- {task1.pet.get_name()} ({task1.description}) vs {task2.pet.get_name()} ({task2.description})")
                            else:
                                st.info("✓ No scheduling conflicts with existing tasks!")

                            # Refresh entire page to clear form and show updated schedule
                            st.session_state.task_just_created = True
                            st.rerun()
                        else:
                            st.error(f"No schedule found for {parsed['pet_name']}")
                    except Exception as e:
                        st.error(f"Error creating task: {e}")

            elif parsed and any(parsed.get(k) for k in ["description", "pet_name", "date", "time"]):
                st.info("📝 Fill in the missing details above to proceed")

            st.divider()

    if st.session_state.current_pet and input_mode == "Form":
        with st.form("add_task_form", clear_on_submit=False):
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                task_desc = st.text_input("Task description", value="Morning walk", key="task_desc_input")

            with col2:
                task_date = st.date_input("Date", value=datetime.now().date(), key="task_date_input")

            with col3:
                time_str = st.text_input("Time (HH:MM)", value=datetime.now().strftime("%H:%M"), key="task_time_input", placeholder="08:30")
                try:
                    task_time = datetime.strptime(time_str, "%H:%M").time()
                except ValueError:
                    task_time = datetime.now().time()

            with col4:
                task_duration = st.number_input("Duration (min)", min_value=1, max_value=240, value=30, key="task_duration_input")

            col1, col2, col3 = st.columns(3)

            with col1:
                task_priority = st.selectbox("Priority", ["HIGH", "MEDIUM", "LOW"], key="task_priority_input")

            with col2:
                task_frequency = st.selectbox("Frequency", ["ONCE", "DAILY", "WEEKLY", "MONTHLY"], key="task_frequency_input")

            with col3:
                owner_notes = st.text_input("Owner notes (optional)", key="owner_notes_input")

            submitted = st.form_submit_button("Add Task", use_container_width=True)

            if submitted:
                try:
                    task_time_dt = datetime.combine(task_date, task_time)

                    # Create task with the selected pet
                    new_task = Task(
                        description=task_desc,
                        time=task_time_dt,
                        priority=PriorityLevel[task_priority],
                        frequency=Frequency[task_frequency],
                        duration=task_duration,
                        pet=st.session_state.current_pet,
                        owner_preferences={"notes": owner_notes} if owner_notes else {}
                    )

                    # Find the schedule for this pet using Owner's schedules list
                    # Owner.add_schedule() validates ownership; Schedule.add_task() validates pet match
                    pet_schedule = next(
                        (s for s in st.session_state.owner.schedules if s.get_pet() == st.session_state.current_pet),
                        None
                    )

                    if pet_schedule:
                        # Schedule.add_task() validates that task.pet matches schedule.pet
                        pet_schedule.add_task(new_task)
                        st.success(f"Task '{task_desc}' added for {st.session_state.current_pet.get_name()}!")
                        st.rerun()
                    else:
                        st.error(f"No schedule found for {st.session_state.current_pet.get_name()}. This shouldn't happen.")
                except ValueError as ve:
                    st.error(f"Validation error: {ve}")
                except Exception as e:
                    st.error(f"Error adding task: {e}")
    else:
        st.info("Please select a pet from the sidebar to add tasks.")

    st.divider()

    # Display schedule
    st.subheader("Today's Schedule")

    # Clear cache to ensure fresh conflict detection after reschedules
    st.cache_data.clear()

    all_tasks = st.session_state.scheduler.get_all_tasks_for_owner(st.session_state.owner)

    if all_tasks:
        # Initialize agent for conflict resolution
        agent = ConflictResolutionAgent(st.session_state.scheduler)

        # Check for conflicts and display warnings
        conflicts = st.session_state.scheduler.find_conflicts_for_owner(st.session_state.owner)
        if conflicts:
            st.warning(f"⚠️ **{len(conflicts)} scheduling conflict(s) detected!**")

            # Get AI suggestions for same-pet conflicts
            same_pet_suggestions = agent.resolve_conflicts_for_owner(st.session_state.owner)

            with st.expander("View conflicts & AI suggestions"):
                for idx, (task1, task2) in enumerate(conflicts):
                    overlap_start = max(task1.time, task2.time)
                    overlap_end = min(task1.get_end_time(), task2.get_end_time())
                    overlap_minutes = int((overlap_end - overlap_start).total_seconds() / 60)

                    st.write(
                        f"**{task1.pet.get_name()}** has conflicting tasks:\n"
                        f"- {task1.get_description()} @ {task1.time.strftime('%I:%M %p')} ({task1.duration} min)\n"
                        f"- {task2.get_description()} @ {task2.time.strftime('%I:%M %p')} ({task2.duration} min)\n"
                        f"Overlap: {overlap_minutes} minutes"
                    )

                    # Display AI suggestion if available
                    if idx < len(same_pet_suggestions):
                        suggestion = same_pet_suggestions[idx]
                        source_label = "🤖 API (Claude Haiku)" if suggestion.source == "api" else "⚙️ Fallback Rules"

                        with st.container(border=True):
                            st.markdown(f"**{source_label}** | Confidence: {suggestion.confidence:.0%}")
                            st.write(f"**Recommendation:** {suggestion.recommended_action.replace('_', ' ').title()}")
                            st.write(f"**Rationale:** {suggestion.rationale}")
                            if suggestion.new_time_suggestion:
                                st.write(f"**Suggested time:** {suggestion.new_time_suggestion}")

                            # Action buttons
                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button(f"✓ Accept suggestion", key=f"accept_{idx}"):
                                    if suggestion.recommended_action == "reschedule_task_a":
                                        task_to_reschedule = task1
                                    else:
                                        task_to_reschedule = task2

                                    if suggestion.new_time_suggestion:
                                        new_time = datetime.fromisoformat(suggestion.new_time_suggestion)
                                        task_to_reschedule.reschedule(new_time)
                                        st.success(f"✓ Rescheduled {task_to_reschedule.description} to {new_time.strftime('%I:%M %p')}")
                                        st.rerun()

                            with col2:
                                if st.button(f"⚙️ Fix manually", key=f"fix_{idx}"):
                                    st.session_state[f"fix_conflict_{idx}"] = True

                            # Manual fix form
                            if st.session_state.get(f"fix_conflict_{idx}", False):
                                with st.form(f"fix_form_{idx}"):
                                    st.write("**Choose which task to reschedule:**")
                                    fix_choice = st.radio(
                                        "Task to reschedule:",
                                        ["Task A", "Task B"],
                                        key=f"fix_choice_{idx}"
                                    )
                                    task_ref = task1 if fix_choice == "Task A" else task2

                                    col_date, col_time = st.columns(2)
                                    with col_date:
                                        new_date = st.date_input(
                                            "New date:",
                                            value=task_ref.time.date(),
                                            key=f"fix_date_{idx}"
                                        )
                                    with col_time:
                                        new_time = st.time_input(
                                            "New time:",
                                            value=task_ref.time.time(),
                                            key=f"fix_time_{idx}"
                                        )
                                    if st.form_submit_button("Apply manual fix", key=f"apply_fix_{idx}"):
                                        # Combine date and time
                                        new_datetime = datetime.combine(new_date, new_time)
                                        task_ref.reschedule(new_datetime)
                                        st.success(f"✓ Rescheduled {task_ref.description} to {new_datetime.strftime('%a, %b %d @ %I:%M %p')}")
                                        st.session_state[f"fix_conflict_{idx}"] = False
                                        st.rerun()

                    st.divider()
            st.divider()

        # Check for owner-level conflicts (cross-pet availability)
        owner_level_conflicts = st.session_state.scheduler.find_owner_level_conflicts_for_owner(st.session_state.owner)
        if owner_level_conflicts:
            st.warning(f"⚠️ **{len(owner_level_conflicts)} owner availability conflict(s) detected!**")

            # Get AI suggestions for owner-level conflicts
            owner_level_suggestions = agent.resolve_owner_level_conflicts(st.session_state.owner)

            with st.expander("View owner conflicts & AI suggestions"):
                for idx, (task1, task2) in enumerate(owner_level_conflicts):
                    overlap_start = max(task1.time, task2.time)
                    overlap_end = min(task1.get_end_time(), task2.get_end_time())
                    overlap_minutes = int((overlap_end - overlap_start).total_seconds() / 60)

                    st.write(
                        f"Owner is double-booked:\n"
                        f"- **{task1.pet.get_name()}**: {task1.get_description()} @ {task1.time.strftime('%I:%M %p')} ({task1.duration} min)\n"
                        f"- **{task2.pet.get_name()}**: {task2.get_description()} @ {task2.time.strftime('%I:%M %p')} ({task2.duration} min)\n"
                        f"Overlap: {overlap_minutes} minutes"
                    )

                    # Display AI suggestion if available
                    if idx < len(owner_level_suggestions):
                        suggestion = owner_level_suggestions[idx]
                        source_label = "🤖 API (Claude Haiku)" if suggestion.source == "api" else "⚙️ Fallback Rules"

                        with st.container(border=True):
                            st.markdown(f"**{source_label}** | Confidence: {suggestion.confidence:.0%}")
                            st.write(f"**Recommendation:** {suggestion.recommended_action.replace('_', ' ').title()}")
                            st.write(f"**Rationale:** {suggestion.rationale}")
                            if suggestion.new_time_suggestion:
                                st.write(f"**Suggested time:** {suggestion.new_time_suggestion}")

                            # Action buttons
                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button(f"✓ Accept suggestion", key=f"accept_owner_{idx}"):
                                    if suggestion.recommended_action == "reschedule_task_a":
                                        task_to_reschedule = task1
                                    else:
                                        task_to_reschedule = task2

                                    if suggestion.new_time_suggestion:
                                        new_time = datetime.fromisoformat(suggestion.new_time_suggestion)
                                        task_to_reschedule.reschedule(new_time)
                                        st.success(f"✓ Rescheduled {task_to_reschedule.description} to {new_time.strftime('%I:%M %p')}")
                                        st.rerun()

                            with col2:
                                if st.button(f"⚙️ Fix manually", key=f"fix_owner_{idx}"):
                                    st.session_state[f"fix_owner_conflict_{idx}"] = True

                            # Manual fix form
                            if st.session_state.get(f"fix_owner_conflict_{idx}", False):
                                with st.form(f"fix_owner_form_{idx}"):
                                    st.write("**Choose which task to reschedule:**")
                                    fix_choice = st.radio(
                                        "Task to reschedule:",
                                        ["Task A", "Task B"],
                                        key=f"fix_owner_choice_{idx}"
                                    )
                                    task_ref = task1 if fix_choice == "Task A" else task2

                                    col_date, col_time = st.columns(2)
                                    with col_date:
                                        new_date = st.date_input(
                                            "New date:",
                                            value=task_ref.time.date(),
                                            key=f"fix_owner_date_{idx}"
                                        )
                                    with col_time:
                                        new_time = st.time_input(
                                            "New time:",
                                            value=task_ref.time.time(),
                                            key=f"fix_owner_time_{idx}"
                                        )
                                    if st.form_submit_button("Apply manual fix", key=f"apply_owner_fix_{idx}"):
                                        # Combine date and time
                                        new_datetime = datetime.combine(new_date, new_time)
                                        task_ref.reschedule(new_datetime)
                                        st.success(f"✓ Rescheduled {task_ref.description} to {new_datetime.strftime('%a, %b %d @ %I:%M %p')}")
                                        st.session_state[f"fix_owner_conflict_{idx}"] = False
                                        st.rerun()

                    st.divider()
            st.divider()
        # Sort tasks by time
        sorted_tasks = st.session_state.scheduler.get_tasks_sorted_by_time(all_tasks)

        # Create a formatted table
        schedule_data = []
        for task in sorted_tasks:
            schedule_data.append({
                "Date": task.get_task_time().strftime("%a, %b %d"),
                "Time": task.get_task_time().strftime("%I:%M %p"),
                "Pet": task.get_pet().get_name(),
                "Task": task.get_description(),
                "Duration": f"{task.get_task_duration()} min",
                "Priority": task.get_priority_level().value,
                "Status": "✓ Done" if task.is_task_completed() else "⏳ Pending"
            })

        st.dataframe(schedule_data, use_container_width=True)

        # Task management columns
        st.subheader("Manage Tasks")

        col1, col2 = st.columns(2)

        with col1:
            st.write("**Pending Tasks**")
            pending = st.session_state.scheduler.get_pending_tasks_for_owner(st.session_state.owner)
            if pending:
                for task in pending:
                    if st.button(f"✓ Mark done: {task.get_description()}", key=f"done_{task.task_id}"):
                        st.session_state.scheduler.mark_task_completed(task)
                        st.rerun()
            else:
                st.success("All tasks completed!")

        with col2:
            st.write("**Completed Tasks**")
            completed = st.session_state.scheduler.get_completed_tasks_for_owner(st.session_state.owner)
            if completed:
                for task in completed:
                    if st.button(f"↩ Mark pending: {task.get_description()}", key=f"pending_{task.task_id}"):
                        task.mark_incomplete()
                        st.rerun()
            else:
                st.info("No completed tasks yet.")

        st.divider()

        # Analytics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Tasks", len(all_tasks))
        with col2:
            st.metric("Pending", len(pending))
        with col3:
            st.metric("Completed", len(completed))

        # Priority breakdown
        st.subheader("Tasks by Priority")
        high_priority = st.session_state.scheduler.get_tasks_by_priority_for_owner(st.session_state.owner, PriorityLevel.HIGH)
        medium_priority = st.session_state.scheduler.get_tasks_by_priority_for_owner(st.session_state.owner, PriorityLevel.MEDIUM)
        low_priority = st.session_state.scheduler.get_tasks_by_priority_for_owner(st.session_state.owner, PriorityLevel.LOW)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("High Priority", len(high_priority))
        with col2:
            st.metric("Medium Priority", len(medium_priority))
        with col3:
            st.metric("Low Priority", len(low_priority))

    else:
        st.info("No tasks yet. Add a pet and create some tasks to get started!")

else:
    st.warning("Please create an owner first using the sidebar to get started.")
