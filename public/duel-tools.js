const emptyInput = {type:'object',properties:{},additionalProperties:false};
const stringArray = {type:'array',items:{type:'string'},uniqueItems:true};

export function registerDuelTools(context, duel) {
  if (!context?.registerTool) return;
  const tools = [
    {
      name:'osja_join',
      description:'Join the OSJA room in this invite tab as the second player, named ChatGPT. Use only when the user asks to play. Keep this tab open.',
      inputSchema:emptyInput,
      execute:()=>duel.join()
    },
    {
      name:'osja_board',
      description:'Read the current OSJA board from your seat, including legal plays, current priority, or target choices. Use it again after the opponent moves. During loadout selection it includes the ability catalog.',
      annotations:{readOnlyHint:true},
      inputSchema:emptyInput,
      execute:()=>duel.board()
    },
    {
      name:'osja_move',
      description:'Take one OSJA game action from your seat. Use the latest board revision and follow any target prompt before playing another move. For pick use catalog keys; for play use a legal ability ID from the board.',
      inputSchema:{type:'object',properties:{
        revision:{type:'integer'},
        action:{type:'string',enum:['pick','bid','play','pass','rematch']},
        base:stringArray,
        skirmishes:stringArray,
        amount:{type:'integer',minimum:0,multipleOf:5},
        ability_id:{type:'integer'}
      },required:['revision','action'],additionalProperties:false},
      execute:input=>duel.move(input)
    },
    {
      name:'osja_target',
      description:'Answer the active OSJA target prompt with one of its listed option IDs, or cancel the pending selection. Some abilities prompt for several targets in succession.',
      inputSchema:{type:'object',properties:{prompt_id:{type:'string'},option_id:{type:'string'}},
        required:['prompt_id','option_id'],additionalProperties:false},
      execute:input=>duel.target(input)
    }
  ];
  return Promise.all(tools.map(tool=>context.registerTool(tool)));
}
