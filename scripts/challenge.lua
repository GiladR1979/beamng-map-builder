-- Only the paired level can activate this extension.
local M = {}
local active, age, refresh = 'waiting', 0, 0
local cars, ui, player, path, gate, progress, score
local actors, passed = {}, {}
local nextCheck = 0

local function here()
  return (getMissionFilename() or ''):lower():find('/__LEVEL__/', 1, true) ~= nil
end

local function show(title, line, menu)
  if not ui then return end
  local view = title and jsonEncode({title=title, line=line, menu=menu or false}) or 'null'
  be:executeJS('(' .. ui .. ')(' .. view .. ')')
end

local function clearTraffic()
  for _, car in ipairs(actors) do
    if be:getObjectByID(car.id) == car.object and car.object ~= be:getPlayerVehicle(0) then
      car.object:delete()
    end
  end
  actors, passed = {}, {}
end

local function cleanup()
  active = 'waiting'
  clearTraffic()
  show()
  cars, ui, player, path = nil, nil, nil, nil
  age, refresh = 0, 0
end

local function menu(title, line)
  active = 'menu'
  clearTraffic()
  M.title, M.line = title, line
  show(title, line, true)
end

local function damage(car)
  local obj = map.objects[car:getID()]
  return obj and obj.damage
end

local function position(p)
  return vec3(p.x, p.y, p.z)
end

local function pose(points)
  local first = position(points[1])
  return first, quatFromDir(position(points[4]) - first, vec3(0, 0, 1))
end

local simple = {covet='covet_base', etk800='etk800_base_wagon', vivace='vivace_sport'}
local function create(spec)
  local pos, rot = pose(spec.path)
  local opts = {pos=pos, rot=rot, autoEnterVehicle=false}
  local config = simple[spec.model]
  if config and settings.getValue('trafficSimpleVehicles', true)
      and FS:fileExists('/vehicles/simple_traffic/' .. config .. '.pc') then
    opts.config = config
    local vehicle = core_vehicles.spawnNewVehicle('simple_traffic', opts)
    if vehicle then return vehicle end
    opts.config = nil
  end
  return core_vehicles.spawnNewVehicle(spec.model, opts)
end

local function run(actor, delay)
  local spec = actor.spec
  local plan = {path=spec.path, startDelay=delay, externalForce=0.65}
  actor.object:queueLuaCommand("input.event('parkingbrake',0,1)")
  actor.object:queueLuaCommand('ai.startFollowing(' .. serialize(plan) .. ')')
  actor.checkAt, actor.pos, actor.label = age + delay + 3, nil, age + 1
end

local function distant(p, playerPos)
  local delta = p - core_camera.getPosition()
  return (p - playerPos):length() > 60 and
    (delta:length() > 260 or delta:dot(core_camera.getForward()) < 0)
end

local function maintain(actor, playerPos)
  local v, spec = be:getObjectByID(actor.id), actor.spec
  if v ~= actor.object then
    v = nil
  elseif not v:getActive() then
    v:setActive(1)
    return
  else
    if spec.line and age >= actor.label then
      local info = {routeID=spec.line, direction='LOCAL', tasklist={}}
      v:queueLuaCommand('controller.onGameplayEvent("bus_onRouteChange",' .. serialize(info) .. ')')
      actor.label = age + 15
    end
    if age < actor.checkAt then return end
    local pos = v:getPosition()
    if not actor.pos or (pos-actor.pos):length() > 3 then
      actor.pos, actor.since = pos, age
      return
    end
    if age-actor.since < 12 or not distant(pos, playerPos) then return end
  end
  local p = position(spec.path[1])
  if not distant(p, playerPos) then return end
  for i=0,be:getObjectCount()-1 do
    local other = be:getObject(i)
    if other and other ~= v and (other:getPosition()-p):length() < 20 then return end
  end
  if not v then
    v = create(spec)
    if not v then return end
    actor.object, actor.id = v, v:getID()
  end
  run(actor, 0)
  return true
end

function M.roam()
  if active ~= 'menu' or not here() then return end
  active = 'roam'
  show()
end

function M.start()
  if active ~= 'menu' or not here() then return end
  local car = be:getPlayerVehicle(0)
  if not car or damage(car) ~= 0 then
    return menu('Fresh car needed', 'Reset or replace your car, then try again.')
  end
  player, path = car:getID(), cars[1].path
  active, age, refresh, gate, progress, score = 'staging', 0, 0, 1, 0, 1000
  show('Clean Drive', 'Getting traffic ready...')
  local p, q = pose(path)
  spawn.safeTeleport(car, p, q, nil, nil, nil, nil, true)
  for i = 2, #cars do
    local spec = cars[i]
    local vehicle = create(spec)
    if not vehicle then return menu('Traffic unavailable', 'Check that the stock vehicles are installed.') end
    table.insert(actors, {id=vehicle:getID(), object=vehicle, spec=spec})
    vehicle:queueLuaCommand("input.event('parkingbrake',1,1)")
  end
end

function M.onVehicleResetted(id)
  if active == 'driving' and id == player then
    menu('Drive interrupted', 'Start again with a fresh car.')
  end
end

local function hint(dir, delta)
  if dir:dot(delta) < 0 then return 'Turn around' end
  local side = dir:cross(delta).z
  if math.abs(side) < 1.5 then return 'Straight' end
  return side > 0 and 'Left' or 'Right'
end

function M.onUpdate(dt, dtSim)
  if not here() then
    if ui or age > 0 then cleanup() end
    return
  end
  if active == 'roam' then return end
  local car = be:getPlayerVehicle(0)
  refresh = refresh - dt
  if active == 'waiting' then
    if not car then return end
    age = age + dt
    if age < 3 then return end
    ui = readFile('/scripts/__MODULE__/menu.js')
    cars = jsonReadFile('/scripts/__MODULE__/routes.json')
    if not ui or not cars or not cars[1] then return cleanup() end
    return menu('Clean Drive', '1,000 points. Stay clear of traffic. Any damage ends the drive.')
  elseif active == 'menu' then
    -- The in-game browser can finish loading after the level.
    if refresh <= 0 then
      show(M.title, M.line, true)
      refresh = 1.5
    end
    return
  end
  if not car or car:getID() ~= player then
    return menu('Car changed', 'Start again in your current vehicle.')
  end
  local amount = damage(car)
  if amount and amount > 0 then
    return menu('Drive failed', 'New dent. Reset the car before trying again.')
  end
  if dtSim <= 0 or amount ~= 0 then return end
  if active == 'staging' then
    age = age + dtSim
    if age < 1 then return end
    for _, actor in ipairs(actors) do
      if be:getObjectByID(actor.id) ~= actor.object then
        return menu('Traffic interrupted', 'Start again to restore traffic.')
      end
      run(actor, actor.spec.startDelay)
    end
    car:queueLuaCommand("input.event('parkingbrake',0,1)")
    active = 'driving'
    nextCheck = age + 1
  end
  local p = car:getPosition()
  age = age + dtSim
  if age >= nextCheck then
    nextCheck = age + 1
    for _, actor in ipairs(actors) do
      if maintain(actor, p) then break end
    end
  end
  for _, actor in ipairs(actors) do
    if not passed[actor.id] and be:getObjectByID(actor.id) == actor.object
        and (actor.object:getPosition() - p):length() < 3 then
      score = math.max(0, score - 100)
      passed[actor.id] = true
    end
  end
  local delta = position(path[gate]) - p
  if delta:length() < 4 then
    if gate == #path then
      return menu('Arrived intact', string.format('%d / 1,000 points', score))
    end
    progress = math.floor(100 * (gate - 1) / (#path - 1))
    gate = math.min(gate + 9, #path)
    delta = position(path[gate]) - p
    refresh = 0
  end
  if refresh <= 0 then
    local nextTurn = hint(car:getDirectionVector(), delta)
    show(string.format('%s  %.0f m', nextTurn, delta:length()),
         string.format('%d points   |   %d%% of route', score, progress))
    refresh = 0.15
  end
end

M.onClientEndMission = cleanup
M.onExtensionUnloaded = cleanup
return M
