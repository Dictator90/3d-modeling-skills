"""Blender material for glTF metallic/roughness with an OpenGL tangent normal."""
import bpy

def material(directory, name='Atlas'):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    output=mat.node_tree.get_output_node('CYCLES')
    bs=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
    if not output or not bs:
        raise ValueError("Expected the default Principled material graph")
    bs.location=(80,300)
    output.location=(430,300)
    def image(key,y):
        tex=nodes.new('ShaderNodeTexImage')
        tex.location=(-640,y)
        tex.image=bpy.data.images.load(str(directory/(key+'.png')),check_existing=False)
        space='sRGB' if key=='BaseColor' else 'Non-Color'
        try:
            tex.image.colorspace_settings.name=space
        except (TypeError,ValueError) as exc:
            raise ValueError(f"{key}: color configuration must provide {space}") from exc
        tex.image.pack()
        return tex.outputs['Color']
    link(image('BaseColor',520),bs.inputs['Base Color'])
    split=nodes.new('ShaderNodeSeparateColor')
    split.location=(-260,180)
    link(image('ORM',180),split.inputs[0])
    link(split.outputs[1],bs.inputs['Roughness'])
    link(split.outputs[2],bs.inputs['Metallic'])
    normal=nodes.new('ShaderNodeNormalMap')
    normal.location=(-260,-250)
    link(image('Normal',-200),normal.inputs['Color'])
    link(normal.outputs[0],bs.inputs['Normal'])
    # glTF exporter reads the red AO channel from this custom socket.
    tree=bpy.data.node_groups.get('glTF Material Output')
    if not tree:
        tree=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        tree.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    group=nodes.new('ShaderNodeGroup')
    group.node_tree=tree
    group.location=(40,530)
    link(split.outputs[0],group.inputs['Occlusion'])
    return mat
