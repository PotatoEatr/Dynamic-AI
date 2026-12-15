#AI Agent System - Saiji Beyer
#Super Cool thing

#Imports
import json
import jsonschema
import ollama 
import os
import shutil

#Performance Settings
Config = {}
Tier = input("Enter performance tier (High/Med/Low): ").lower()
if Tier not in ["high", "med", "low"]:
    exit("Invalid performance tier. Please enter High, Med, or Low.")
with open(f"Config/{Tier}.json") as f:
    Config = json.load(f)

#Vars
Model = Config['Model']
ManagerModel = Config["ManagerModel"]
MaxAgents = Config["MaxAgents"]
ContextLength = Config["ContextLength"]
ThinkTime = Config["MaxThinkTime"]
ManagerThinking = Config["ManagerThinking"]
Prompt = ""
Output = ""
BotCountMem = []
BotCountFormat = {
    "type": "object",
    "properties": {
        "BotCount": 
        {"type": "integer", "minimum": 1, "maximum": MaxAgents}   
    },
    "required": ["BotCount"],
    "additionalProperties": False
}
BotList={}
SubPromptFormat = {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False
    }
ManagerMem = []
SharedMem = []
SharedContext = {}
SubPromptResponse = ""
BotCountResponse = ""
BotCountTest = {}
Validator = jsonschema.Draft7Validator({})

#Initialize Memory
os.makedirs("Memory", exist_ok=True)
for File in os.listdir("Templates"):
    if not os.path.exists(f"Memory/{File}"):
        shutil.copy(f"Templates/{File}", f"Memory/{File}")

#Run System
while True:

    #Read Memory
    with open("Memory/BotCountMem.json") as f:
        BotCountMem = json.load(f)
    with open("Memory/PromptGeneratorMem.json") as f:
        PromptGeneratorMem = json.load(f)
    with open("Memory/ManagerMem.json") as f:
        ManagerMem = json.load(f)
    with open("Memory/SharedMem.json") as f:
        SharedMem = json.load(f)

    #Input prompt
    Prompt = input("Prompt: ")
    if Prompt.lower() == "exit" or Prompt.lower() == "break" or Prompt.lower() == "quit" or Prompt.lower() == "stop" or Prompt.lower() == "end":
        break
    SharedMem.append({"role": "user", "content": Prompt})

    #Build Shared Context
    SharedContext = {
        "role": "user",
        "content": (
            f"Shared Memory: {json.dumps(SharedMem[-21:-1], indent=4)}\n"
            f"Current Prompt: {Prompt}\n"
        )
    }

    #Evaluate Prompt
    Validator = Validator.evolve(schema= BotCountFormat)
    BotCountTest = []
    BotCountMem.append({"role": "user", "content": Prompt})
    while not Validator.is_valid(BotCountTest):
        BotCountResponse = ollama.chat(
            model = ManagerModel,
            messages = BotCountMem[:-1] + [SharedContext],
            format = BotCountFormat,
            think = ManagerThinking,
            options = {"max_think_time": ThinkTime}
        )
        try:
            BotCountTest = json.loads(BotCountResponse.message.content)
        except json.JSONDecodeError:
            continue
    BotCount = BotCountTest["BotCount"]
    BotCountMem.append({"role": "assistant", "content": json.dumps({"BotCount": BotCount})})

    #Format SubPrompt
    SubPromptFormat["properties"].clear()
    SubPromptFormat["required"].clear()
    for i in range (1,BotCount+1):
        SubPromptFormat["properties"][f"Bot{i}"] = {
            "type": "object",
            "properties": {
                "Expertise": {"type": "string"},
                "SubPrompt": {"type": "string"}
            },
            "required": ["Expertise", "SubPrompt"],
            "additionalProperties": False
        }
        SubPromptFormat["required"].append(f"Bot{i}")

    #Generate SubPrompt
    Validator = Validator.evolve(schema= SubPromptFormat)
    SubPromptTest = []
    PromptGeneratorMem.append({"role": "user", "content": Prompt})
    while not Validator.is_valid(SubPromptTest):
        SubPromptResponse = ollama.chat(
            model = ManagerModel,
            messages = PromptGeneratorMem[:-1] + [SharedContext],
            format = SubPromptFormat,
            think = ManagerThinking,
            options = {"max_think_time": ThinkTime}
        )
        try:
            SubPromptTest = json.loads(SubPromptResponse.message.content)
        except json.JSONDecodeError:
            continue
    SubPrompt = SubPromptTest
    PromptGeneratorMem.append({"role": "assistant", "content": json.dumps(SubPrompt)})

    #Run Agents
    BotList.clear()
    for i in range (1,BotCount+1):
        BotList[f"Bot{i}"] = ollama.generate(
            model = Model,
            prompt = SubPrompt[f"Bot{i}"]["SubPrompt"],
    system = f"You are an AI Agent with the following Expertise: {SubPrompt[f'Bot{i}']['Expertise']}. You will respond to the given prompt based on your expertise in as few sentences as possible.",
            think = False,
            options = {"max_think_time": ThinkTime}
        ).response

    #Output Results
    ManagerMem.append({"role": "user", "content": f"Original Prompt: {Prompt}\nAgent Responses: {json.dumps(BotList)}"})
    Output = ollama.chat(
        model = ManagerModel,
        messages = ManagerMem[:-1] + [
            {
                "role": "user",
                "content": (
                    f"Context: {SharedContext['content']}\n"
                    f"Agent Responses: {json.dumps(BotList, indent=4)}"
                )
            }
        ],
        think = False,
        options = {"num_ctx": ContextLength, "max_think_time": ThinkTime}
    ).message.content
    ManagerMem.append({"role": "assistant", "content": Output})
    SharedMem.append({"role": "assistant", "content": Output})

    #Save Memory
    with open("Memory/BotCountMem.json", "w") as f:
        json.dump(BotCountMem, f, indent=4)
    with open("Memory/PromptGeneratorMem.json", "w") as f:
        json.dump(PromptGeneratorMem, f, indent=4)
    with open("Memory/ManagerMem.json", "w") as f:
        json.dump(ManagerMem, f, indent=4)
    with open("Memory/SharedMem.json", "w") as f:
        json.dump(SharedMem, f, indent=4)  

    #Output
    print(f"Output: {Output}")
