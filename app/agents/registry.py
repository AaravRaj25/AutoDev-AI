"""Central registry mapping AgentName -> agent instance."""
from app.agents.coding_agent import CodingAgent
from app.agents.debug_agent import DebugAgent
from app.agents.deployment_agent import DeploymentAgent
from app.agents.documentation_agent import DocumentationAgent
from app.agents.planner_agent import PlannerAgent
from app.agents.repository_agent import RepositoryAgent
from app.agents.review_agent import ReviewAgent
from app.agents.testing_agent import TestingAgent
from app.models.agent_run import AgentName

AGENT_REGISTRY = {
    AgentName.PLANNER: PlannerAgent(),
    AgentName.REPOSITORY: RepositoryAgent(),
    AgentName.CODING: CodingAgent(),
    AgentName.DEBUG: DebugAgent(),
    AgentName.TESTING: TestingAgent(),
    AgentName.REVIEW: ReviewAgent(),
    AgentName.DOCUMENTATION: DocumentationAgent(),
    AgentName.DEPLOYMENT: DeploymentAgent(),
}
