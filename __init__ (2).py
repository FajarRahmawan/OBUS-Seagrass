# -*- coding: utf-8 -*-
def classFactory(iface):
    from .plugin import BlueCarbonSeagrassPlugin
    return BlueCarbonSeagrassPlugin(iface)
