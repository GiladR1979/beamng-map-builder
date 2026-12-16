-- Disposable test profile only.
local M={}
local cfg,folder,heading,base
local actors,track={},{}
local jobs={}
local wall,t,frame,phase=0,0,0,0
local function status(msg)
  writeFile(folder..'state.txt',msg)
  log('I','mapPreview',msg)
end

local function ease(a)
  a=math.max(0,math.min(1,a))
  return a*a*(3-2*a)
end

local function camera(car,dt)
  local f=car:getDirectionVector()
  local p=car:getPosition()
  local a=1-math.exp(-dt*5.5)
  heading=heading and (heading+(f-heading)*a):normalized() or f
  base=base and base+(p-base)*math.min(1,a*2) or p
  local intro=1-ease(t/7)
  local eye=base-heading*(6.1+intro*0.6)+vec3(0,0,2.5+intro*0.9)
  local target=base+heading*4.6+vec3(0,0,0.55)
  local q=quatFromDir(target-eye,vec3(0,0,1))
  core_camera.setPosRot(0,eye.x,eye.y,eye.z,q.x,q.y,q.z,q.w)
  core_camera.setFOV(0,59)
end

local function onUpdate(dt,dtSim)
  local car=be:getPlayerVehicle(0)
  if not car or not getMissionFilename():find('__LEVEL__',1,true) then return end
  if not cfg then
    cfg=jsonReadFile('/drive-route.json')
    folder='/'..cfg.folder..'/'
    status('loading '..car:getJBeamFilename())
  end
  if FS:fileExists(folder..'stop') then shutdown(0) return end
  wall=wall+math.min(dt,0.2)
  if phase==0 then
    if wall<5 then return end
    local misses=0
    for index,q in ipairs(cfg.rays) do
      local hit=castRayStatic(vec3(q[1],q[2],q[3]+1.8), vec3(0,0,-1),4)
      if not hit or hit~=hit or math.abs(hit-1.8)>q[4] then
        misses=misses+1
        if misses<=12 then
          local nearby=0
          for _,o in ipairs({{.04,0},{-.04,0},{0,.04},{0,-.04}}) do
            local d=castRayStatic(vec3(q[1]+o[1],q[2]+o[2],q[3]+1.8),vec3(0,0,-1),4)
            if d and math.abs(d-1.8)<=q[4] then nearby=nearby+1 end
          end
          log('W','mapPreview','failed index '..(index-1)..' distance '..tostring(hit)..' nearby '..nearby..'/4')
        end
      end
    end
    status('surface rays '..#cfg.rays..' failures '..misses)
    if misses>0 then shutdown(1) return end
    guihooks.trigger('ShowApps',false)
    if ui_visibility then ui_visibility.set(false) end
    if #cfg.cars==0 then
      screenshot.doScreenshot(nil,nil,folder..'spawn','jpg')
      phase=6
      wall=0
      return
    end
    actors[1]=car
    for i=2,#cfg.cars do
      local spec=cfg.cars[i]
      local p=spec.path[1]
      actors[i]=core_vehicles.spawnNewVehicle(spec.model,{pos=vec3(p.x,p.y,p.z),autoEnterVehicle=false})
      if not actors[i] then status('spawn error '..i) shutdown(1) return end
    end
    status('spawned '..#actors)
    phase=1
    wall=0
  elseif phase==1 then
    if wall<3 then return end
    commands.setFreeCamera()
    simTimeAuthority.pause(false,false)
    simTimeAuthority.setInstant(0.8)
    for i,actor in ipairs(actors) do
      local spec=cfg.cars[i]
      actor:queueLuaCommand('ai.startFollowing('..serialize({path=spec.path,startDelay=spec.startDelay,externalForce=0.65})..')')
    end
    status('starting '..car:getJBeamFilename())
    phase=2
    wall=0
  elseif phase==2 then
    if t<0.65 then
      camera(car,0.4)
      if dtSim>0 then t=t+dtSim end
      return
    end
    status('ready at '..t)
    phase=3
    t=0
  elseif phase==3 then
    if dtSim<=0 then
      if wall>4 then status('no sim frames '..frame) shutdown(1) end
      return
    end
    wall=0
    t=t+dtSim
    frame=frame+1
    local p=car:getPosition()
    camera(car,dtSim)
    local row={t}
    for i,actor in ipairs(actors) do
      local p=actor:getPosition()
      local v=actor:getVelocity():length()
      local obj=map.objects[actor:getID()]
      row[i+1]={p.x,p.y,p.z,v,obj and obj.damage or -1}
    end
    track[frame]=row
    if not cfg.pilot or frame<=15 or frame%15==0 then
      local id=screenshot.createScreenshotTracked({filename=folder..string.format('f%05d',frame),writeJPG=true,
        superSampling=1,tiles=1,overlap=0,rescaleFactor=1,upload=false,bufferType='color',jobType='full'})
      if not id or id==0 then status('capture failed '..frame) shutdown(1) return end
      table.insert(jobs,id)
    end
    if frame%50==0 or frame==1 then
      status(string.format('frame %d time %.3f at %.2f %.2f %.2f speed %.2f',frame,t,unpack(row[2])))
      jsonWriteFile(folder..'track.tmp.json',track,false)
    end
    if t>=cfg.duration-0.35 then
      phase=5
      jsonWriteFile(folder..'track.json',track,false)
      status('done '..frame)
    end
  elseif phase==5 then
    for _,id in ipairs(jobs) do
      local result=screenshot.getScreenshotCompletion(id)
      if not result and wall<8 then return end
      if not result or result.phase~='done' then status('save failed '..id) shutdown(1) return end
    end
    screenshot.clearScreenshotJobs()
    jobs={}
    phase=6
  elseif phase==6 and wall>1 then
    shutdown(0)
  end
end
M.onUpdate=onUpdate
return M
