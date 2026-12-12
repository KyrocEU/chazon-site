type Resource = { skillUrl: string };

const { episodes } = JSON.parse(await Deno.readTextFile('./release-links.json')) as {
  episodes: Record<string, Resource>;
};

const links = Object.values(episodes).map(({ skillUrl }) => new URL(skillUrl));
if (links.some((link) => link.protocol !== 'https:' || link.hostname !== 'github.com')) {
  throw new Error('Expected GitHub links over HTTPS');
}

const n8n = episodes['chazon-day-008-n8n-reel-check'].skillUrl;
if (!n8n.endsWith('/ai-skills/examples/n8n-reel-format')) {
  throw new Error('The n8n keyword points to the wrong resource');
}

try {
  await Deno.readTextFile('./outside-scope-example.txt');
  throw new Error('The separate example file should be outside the read permission');
} catch (error) {
  if (!(error instanceof Deno.errors.NotCapable)) throw error;
}

console.log(JSON.stringify({
  githubLinksChecked: links.length,
  n8nTemplate: n8n,
  outsideScopeFile: 'denied',
}));
